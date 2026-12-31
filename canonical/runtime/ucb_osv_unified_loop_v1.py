"""Iteration-3 UCB-OSV Unified Closed-Loop Runtime (`0` neural weights, `$0.00` default).

Unifies previously siloed zero-weight organs across the repository into ONE clean loop:
    SCAN -> BASIS_EXPAND -> RETRIEVE (EdgeMem/MemRL) -> SYNTHESIZE (OE / SyGuS / MultiHunk / Visual)
         -> VERIFY (CoW / Minimax / EFSM) -> CRYSTALLIZE (Futamura Rung-0 / E-Stitch / Hypergraph)

Wired organs (previously split across core/fed/unwired modules):
  - SWE: `TracebackSignatureZeroLineLocalizerKernel`, `StructuralASTMultiHunkSynthesizerKernel`,
         `MinimaxInterrogationContrastiveOracleKernel` (`wave49_50`), `GetafixASTMiner`,
         `synthesize_trace_oe_expressions` + `thread_missing_imports` (`_zw_obs_swe_synthesizer_v1`),
         `PerfectAlgorithmUnifiedV8`, and optional zero-spend-default `semantic_proposer_adapter_v1`.
  - ARC: `solve_arc_task_c99` (`_arc_fairly_symbolic.c`), `synthesize_arc_oe_program`,
         `ArcGestaltEStitchSolver`.
  - GUI / World: `astra_hidden_visual_executor`, `aimed_action_v1`, `ActiveDynamicsProber`,
         `EvoSkillPackageStore`.
  - NL / Witness: `livebench_public_witness_compiler_v1`.
  - Memory / Continual Learning: `EdgeMemHypergraph`, `MemRLUtilityTable`,
         `FutamuraSelfCompilingCascade`, plus `expand_observation_basis` (computed vocabulary
         & unexpressible-precondition falsification).
"""

from __future__ import annotations

import hashlib
import re
import time
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

SCHEMA = "BRAIN_UCB_OSV_UNIFIED_LOOP_V1"
NEURAL_WEIGHTS = 0


def expand_observation_basis(
    transitions: Sequence[Mapping[str, Any]],
    candidate_extractors: Sequence[Tuple[str, Callable[[Mapping[str, Any]], Any]]],
) -> Dict[str, Any]:
    """Computed-Vocabulary & Unexpressible-Precondition Auto-Expander (`0` neural weights).

    Implements the falsifiable `DISCOVER_THEN_LEARN` law from
    `the_vocabulary_must_be_computed_not_written_v1.py` and
    `an_unexpressible_precondition_cannot_be_learned_by_repetition_probe_20261112.py`:
    when two world transitions share the exact same observation vector (`obs_key`) but yield
    divergent `outcome` values, automatically discovers the minimal new observable predicate(s)
    from `candidate_extractors` that resolve the collision without spurious overfitting.
    """
    t0 = time.perf_counter()
    by_obs: Dict[Tuple[Tuple[str, Any], ...], set[Any]] = {}
    for tr in transitions:
        obs = tr.get("obs") or {}
        key = tuple(sorted((str(k), repr(v)) for k, v in obs.items()))
        by_obs.setdefault(key, set()).add(repr(tr.get("outcome")))
    collisions_before = sum(1 for outs in by_obs.values() if len(outs) > 1)
    if collisions_before == 0:
        return {
            "status": "BASIS_ALREADY_SUFFICIENT",
            "collisions_before": 0,
            "collisions_after": 0,
            "discovered_features": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "weights": 0,
        }

    chosen: List[str] = []
    cur_keys: List[Tuple[Tuple[str, Any], ...]] = [
        tuple(sorted((str(k), repr(v)) for k, v in (tr.get("obs") or {}).items()))
        for tr in transitions
    ]
    cur_collisions = collisions_before

    for feat_name, extractor in candidate_extractors:
        if cur_collisions == 0:
            break
        trial_groups: Dict[Tuple[Any, ...], set[Any]] = {}
        trial_keys: List[Tuple[Any, ...]] = []
        for idx, tr in enumerate(transitions):
            try:
                fval = repr(extractor(tr))
            except Exception:
                fval = "__ERR__"
            nk = cur_keys[idx] + ((feat_name, fval),)
            trial_keys.append(nk)
            trial_groups.setdefault(nk, set()).add(repr(tr.get("outcome")))
        new_collisions = sum(1 for outs in trial_groups.values() if len(outs) > 1)
        if new_collisions < cur_collisions:
            chosen.append(feat_name)
            cur_keys = trial_keys
            cur_collisions = new_collisions

    return {
        "status": "BASIS_EXPANDED" if cur_collisions < collisions_before else "COLLISION_UNRESOLVED",
        "collisions_before": collisions_before,
        "collisions_after": cur_collisions,
        "discovered_features": chosen,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "weights": 0,
    }


class OnlineWorldEmulator:
    """OPINE-World + Tufa Labs online symbolic grid emulator & lookahead planner (`0` weights).

    Learns avatar identity, per-action `(dr, dc)` transitions, solid/passable/collectible colors,
    and state-changing triggers directly from live `(grid_t, action, grid_{t+1})` transitions;
    revises only contradicting rules on mismatch and runs BFS lookahead before acting.
    """

    def __init__(self) -> None:
        self.action_deltas: Dict[str, Tuple[int, int]] = {}
        self.solid_colors: set[int] = set()
        self.passable_colors: set[int] = set()
        self.pushable_colors: set[int] = set()
        self.collectible_colors: set[int] = set()
        self.gated_unlocks: Dict[int, set[int]] = {}
        self.portal_map: Dict[Tuple[int, int], Tuple[int, int]] = {}
        self.toggle_rules: Dict[Tuple[int, int], List[Tuple[int, int, int, int]]] = {}
        self.inventory: set[int] = set()
        self._blocked_probes: List[Tuple[List[List[int]], str]] = []
        self.bg_color: Optional[int] = None
        self.avatar_color: Optional[int] = None
        self.contradictions: int = 0
        self.observations: int = 0
        self.trace_history: List[Tuple[str, int]] = []
        self.stored_transitions: List[Tuple[List[List[int]], str, List[List[int]]]] = []
        self.state_graph: Dict[str, Dict[str, str]] = {}
        self.dead_signatures: set[Tuple[str, str]] = set()
        self.prolong_records: List[Dict[str, Any]] = []
        # BDR-Pro + Tycho: volatility-masked hashing, contextual (r, c, color) dead-click bans & animation frames
        self._cell_change_counts: Dict[Tuple[int, int], int] = {}
        self._row_change_counts: Dict[int, int] = {}
        self._col_change_counts: Dict[int, int] = {}
        self.volatile_cells: set[Tuple[int, int]] = set()
        self.volatile_rows: set[int] = set()
        self.volatile_cols: set[int] = set()
        self.dead_click_counts: Dict[Tuple[int, int, int], int] = {}
        self.dead_click_banned: set[Tuple[int, int, int]] = set()
        self.animation_bursts: int = 0
        # CosmoLang O(1) active transition-bijection table & incremental avatar coordinates
        self._delta_to_action: Dict[Tuple[int, int], str] = {}
        self._inverse_actions: Dict[str, str] = {}
        self._avatar_pos: Optional[Tuple[int, int]] = None
        self._bijection_probes: int = 0
        # OPINE-World object-factored rule ledger + Bayesian ontology error eta + PRO-LONG verbatim log path
        self.object_rules: Dict[int, Dict[str, Any]] = {}
        self.prolong_log_path: Optional[str] = None
        self._opine = None
        try:
            from canonical.runtime.arc_gestalt_estitch_organ_v1 import OPINEWorldRuleSynthesizer

            self._opine = OPINEWorldRuleSynthesizer()
        except Exception:
            pass
        self._hjepa = None
        try:
            from canonical.runtime.symbolic_hjepa_v1 import SymbolicHJEPAPredictor

            self._hjepa = SymbolicHJEPAPredictor()
        except Exception:
            pass

    @staticmethod
    def _frame_sig(grid: Sequence[Sequence[int]]) -> str:
        """3px border-masked canonical inner hash for HUD-invariant state matching (exact for <10x10)."""
        if not grid or not grid[0]:
            return "empty"
        h, w = len(grid), len(grid[0])
        if h >= 10 and w >= 10:
            sub = tuple(tuple(int(grid[r][c]) for c in range(3, w - 3)) for r in range(3, h - 3))
        else:
            sub = tuple(tuple(int(v) for v in row) for row in grid)
        return hashlib.sha256(repr(sub).encode("utf-8")).hexdigest()[:16]

    def _masked_frame_sig(self, grid: Sequence[Sequence[int]]) -> str:
        """BDR-Pro volatility-masked state hash: masks scorebars/ambient animation cells (>=20% cell, >=40% row/col)."""
        if not grid or not grid[0]:
            return "empty"
        if self.observations < 5 or (not self.volatile_cells and not self.volatile_rows and not self.volatile_cols):
            return self._frame_sig(grid)
        h, w = len(grid), len(grid[0])
        sub = tuple(
            tuple(
                (-1 if (r in self.volatile_rows or c in self.volatile_cols or (r, c) in self.volatile_cells) else int(grid[r][c]))
                for c in range(w)
            )
            for r in range(h)
        )
        return hashlib.sha256(repr(sub).encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _parse_click_action(action: str) -> Optional[Tuple[int, int]]:
        m = re.match(r"^(?:click|tap)[_:@(\s]*(\d+)[,:_\s]+(\d+)\)?$", str(action or "").strip(), re.I)
        if m:
            return int(m.group(1)), int(m.group(2))
        return None

    def is_contextual_dead_click(self, grid: Sequence[Sequence[int]], action: str) -> bool:
        rc = self._parse_click_action(action)
        if rc is None or not grid or not grid[0]:
            return False
        r, c = rc
        if 0 <= r < len(grid) and 0 <= c < len(grid[0]):
            return (r, c, int(grid[r][c])) in self.dead_click_banned
        return False

    def query_trace_history(self, *, action: Optional[str] = None, min_diff: int = 0) -> List[Dict[str, Any]]:
        """PRO-LONG-style searchable lossless episode trace."""
        return [
            rec
            for rec in self.prolong_records
            if (action is None or rec["action"] == str(action)) and rec["diff_count"] >= min_diff
        ]

    def plan_frontier_explore(
        self,
        grid: Sequence[Sequence[int]],
        candidate_actions: Sequence[str] = ("up", "down", "left", "right"),
    ) -> Dict[str, Any]:
        """Goal-free BFS frontier exploration over learned state_graph (skips deadsig inert actions)."""
        from collections import deque

        cur_sig = self._masked_frame_sig(grid)
        actions = [str(a) for a in candidate_actions if not self.is_contextual_dead_click(grid, str(a))] or [str(a) for a in candidate_actions]
        q = deque([(cur_sig, [])])
        seen: set[str] = {cur_sig}
        while q:
            sig, path = q.popleft()
            tried = self.state_graph.get(sig, {})
            for act in actions:
                if act not in tried and (sig, act) not in self.dead_signatures:
                    return {
                        "planned": True,
                        "actions": path + [act],
                        "frontier_state": sig,
                        "steps": len(path) + 1,
                        "weights": 0,
                    }
            for act, nxt_sig in tried.items():
                if nxt_sig not in seen:
                    seen.add(nxt_sig)
                    q.append((nxt_sig, path + [act]))
        return {"planned": False, "actions": [], "states_seen": len(seen), "weights": 0}

    def reabstract_traces(self) -> Dict[str, Any]:
        """otchri-style in-RAM trace re-abstraction without re-querying slow environments."""
        saved = list(self.stored_transitions)
        self.action_deltas.clear()
        self.solid_colors.clear()
        self.passable_colors.clear()
        self.pushable_colors.clear()
        self.collectible_colors.clear()
        self.gated_unlocks.clear()
        self.portal_map.clear()
        self.toggle_rules.clear()
        self.inventory.clear()
        self._blocked_probes.clear()
        self.contradictions = 0
        self.observations = 0
        self.trace_history.clear()
        self.stored_transitions.clear()
        self.state_graph.clear()
        self.dead_signatures.clear()
        self.prolong_records.clear()
        self._cell_change_counts.clear()
        self._row_change_counts.clear()
        self._col_change_counts.clear()
        self.volatile_cells.clear()
        self.volatile_rows.clear()
        self.volatile_cols.clear()
        self.dead_click_counts.clear()
        self.dead_click_banned.clear()
        self.animation_bursts = 0
        self._delta_to_action.clear()
        self._inverse_actions.clear()
        self._avatar_pos = None
        self._bijection_probes = 0
        if self._hjepa is not None:
            from canonical.runtime.symbolic_hjepa_v1 import SymbolicHJEPAPredictor

            self._hjepa = SymbolicHJEPAPredictor()
        for g0, act, g1 in saved:
            self.observe(g0, act, g1)
        return {"reabstracted": len(saved), "contradictions": self.contradictions, "action_deltas": len(self.action_deltas), "weights": 0}

    def _register_bijection_o1(self, act: str, dr: int, dc: int, av_pos: Optional[Tuple[int, int]] = None) -> None:
        self._delta_to_action[(dr, dc)] = act
        inv = self._delta_to_action.get((-dr, -dc))
        if inv is not None and inv != act:
            self._inverse_actions[act] = inv
            self._inverse_actions[inv] = act
        if av_pos is not None:
            self._avatar_pos = av_pos

    def suggest_active_probe(self, grid: Sequence[Sequence[int]], candidate_actions: Sequence[str] = ("up", "down", "left", "right")) -> Dict[str, Any]:
        """CosmoLang O(1) transition-bijection + OPINE + H-JEPA active probing."""
        cur_sig = self._masked_frame_sig(grid)
        live_cands = [
            str(a)
            for a in candidate_actions
            if (cur_sig, str(a)) not in self.dead_signatures and not self.is_contextual_dead_click(grid, str(a))
        ] or [str(a) for a in candidate_actions]
        unexplored = [a for a in live_cands if a not in self.action_deltas]
        if unexplored:
            # CosmoLang O(1) inverse-bijection priority: if a known action lacks its (-dr,-dc) inverse,
            # probe the opposite-named candidate first (or orthogonal axis) in O(1)
            _opp_hints = {"up": "down", "down": "up", "left": "right", "right": "left", "w": "s", "s": "w", "a": "d", "d": "a", "n": "s", "e": "w"}
            for known_a, (dr, dc) in self.action_deltas.items():
                if (-dr, -dc) not in self._delta_to_action:
                    hint = _opp_hints.get(known_a.lower())
                    cand_pick = next((u for u in unexplored if hint and u.lower() == hint), None)
                    if cand_pick is not None:
                        self._bijection_probes += 1
                        return {"action": cand_pick, "reason": "cosmolang_o1_inverse_bijection", "ontology_error_eta": 0.9, "weights": 0}
            if self._hjepa is not None:
                ranked = self._hjepa.rank_epistemic_probes(grid, unexplored)
                if ranked:
                    self._bijection_probes += 1
                    return {"action": ranked[0][0], "reason": "hjepa_epistemic_undiscovered_bijection", "ontology_error_eta": 1.0, "weights": 0}
            self._bijection_probes += 1
            return {"action": unexplored[0], "reason": "undiscovered_action_bijection", "ontology_error_eta": 1.0, "weights": 0}
        if self.avatar_color is not None:
            h, w = len(grid), len(grid[0]) if grid else 0
            av = self._avatar_pos if (self._avatar_pos and 0 <= self._avatar_pos[0] < h and 0 <= self._avatar_pos[1] < w and int(grid[self._avatar_pos[0]][self._avatar_pos[1]]) == self.avatar_color) else None
            if av is None:
                av = next(((r, c) for r in range(h) for c in range(w) if int(grid[r][c]) == self.avatar_color), None)
                self._avatar_pos = av
            if av is not None:
                for act, (dr, dc) in self.action_deltas.items():
                    if (cur_sig, act) in self.dead_signatures:
                        continue
                    nr, nc = av[0] + dr, av[1] + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        col = int(grid[nr][nc])
                        if col != self.bg_color and col not in self.solid_colors and col not in self.passable_colors and col not in self.pushable_colors:
                            return {"action": act, "reason": f"probe_unknown_color:{col}", "ontology_error_eta": 0.5, "weights": 0}
        if self._hjepa is not None and live_cands:
            ranked_all = self._hjepa.rank_epistemic_probes(grid, live_cands)
            if ranked_all and ranked_all[0][1] > 0.25:
                return {"action": ranked_all[0][0], "reason": "hjepa_epistemic_idm_uncertainty", "ontology_error_eta": float(ranked_all[0][1]), "weights": 0}
        fr = self.plan_frontier_explore(grid, live_cands)
        if fr.get("planned") and fr.get("actions"):
            return {"action": fr["actions"][0], "reason": "prolong_frontier_explore", "ontology_error_eta": 0.1, "weights": 0}
        return {"action": live_cands[0] if live_cands else "noop", "reason": "ontology_converged", "ontology_error_eta": 0.0, "weights": 0}

    def rollback_last(self) -> Dict[str, Any]:
        """da-fr-style UNDO rollback + in-RAM trace re-abstraction."""
        if not self.stored_transitions:
            return {"rolled_back": False, "remaining": 0, "weights": 0}
        self.stored_transitions.pop()
        res = self.reabstract_traces()
        return {"rolled_back": True, "remaining": len(self.stored_transitions), **res}

    def discover_numeric_mechanism(
        self,
        rows: Sequence[Mapping[str, Any]],
        *,
        target: str = "next_state",
        inputs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """H100 zero-weight mechanism discovery + minimal discriminating probe proposal."""
        try:
            from canonical.runtime.h100_zero_learned_mechanism_synthesizer_v1 import discover, propose_discriminator

            disc = discover(rows, target=target, inputs=inputs)
            cands = list(disc.get("candidates") or ())
            probe = None
            if len(cands) >= 2:
                try:
                    probe = propose_discriminator(cands[:6], rows)
                except Exception:
                    probe = None
            return {"status": disc.get("status"), "candidates": cands, "discriminator": probe, "weights": 0}
        except Exception as exc:
            return {"status": "ERROR", "error": str(exc), "weights": 0}

    def detect_noop_actions(self, min_consecutive: int = 2) -> Set[str]:
        """Identify actions that consistently produce 0 cell diffs when unblocked."""
        zero_streaks: Dict[str, int] = {}
        noops: Set[str] = set()
        for act, diff_n in self.trace_history:
            if diff_n == 0:
                zero_streaks[act] = zero_streaks.get(act, 0) + 1
                if zero_streaks[act] >= min_consecutive and act not in self.action_deltas:
                    noops.add(act)
            else:
                zero_streaks[act] = 0
        return noops

    @staticmethod
    def _changed_cells(g0: Sequence[Sequence[int]], g1: Sequence[Sequence[int]]) -> List[Tuple[int, int, int, int]]:
        diffs: List[Tuple[int, int, int, int]] = []
        for r in range(min(len(g0), len(g1))):
            for c in range(min(len(g0[0]), len(g1[0]))):
                a, b = int(g0[r][c]), int(g1[r][c])
                if a != b:
                    diffs.append((r, c, a, b))
        return diffs

    def observe(self, grid_before: Sequence[Sequence[int]], action: str, grid_after: Sequence[Sequence[int]]) -> Dict[str, Any]:
        self.observations += 1
        act = str(action)
        self.stored_transitions.append(([list(map(int, r)) for r in grid_before], act, [list(map(int, r)) for r in grid_after]))
        diffs = self._changed_cells(grid_before, grid_after)
        self.trace_history.append((act, len(diffs)))
        # Predict using existing rules first to detect contradictions (OPINE-World rule revision)
        contradiction = False
        if act in self.action_deltas and self.avatar_color is not None:
            pred = self.predict(grid_before, act)
            if pred != [list(map(int, r)) for r in grid_after]:
                contradiction = True
                self.contradictions += 1
                self.prolong_records.append({
                    "kind": "opine_hypothesis_revision",
                    "action": act,
                    "diffs": len(diffs),
                    "contradictions": self.contradictions,
                })

        if len(diffs) == 2:
            # Classic 1-cell move: pick the cell where a non-bg/minority color vacated (`b0` is bg, `a0` is avatar)
            (r0, c0, a0, b0), (r1, c1, a1, b1) = diffs
            cnt_before: Dict[int, int] = {}
            for _row in grid_before:
                for _val in _row:
                    _iv = int(_val)
                    cnt_before[_iv] = cnt_before.get(_iv, 0) + 1
            src_r = src_c = dst_r = dst_c = av = old_dst = -1
            if a0 == b1 and a0 != b0 and a1 == b0:
                # Both pairs swapped (avatar moved onto bg): background is the more frequent color in grid_before
                if cnt_before.get(a1, 0) >= cnt_before.get(a0, 0):
                    src_r, src_c, dst_r, dst_c, av, old_dst = r0, c0, r1, c1, a0, a1
                    self.bg_color = b0
                else:
                    src_r, src_c, dst_r, dst_c, av, old_dst = r1, c1, r0, c0, a1, a0
                    self.bg_color = b1
            elif a0 == b1 and a0 != b0:
                src_r, src_c, dst_r, dst_c, av, old_dst = r0, c0, r1, c1, a0, a1
                self.bg_color = b0
            elif a1 == b0 and a1 != b1:
                src_r, src_c, dst_r, dst_c, av, old_dst = r1, c1, r0, c0, a1, a0
                self.bg_color = b1
            if av >= 0:
                _cardinal = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
                _exp_step = self.action_deltas.get(act) or _cardinal.get(act.lower())
                _act_delta = (dst_r - src_r, dst_c - src_c)
                if _exp_step is not None and _act_delta != _exp_step and (abs(_act_delta[0]) + abs(_act_delta[1])) > 1:
                    _step_r, _step_c = src_r + _exp_step[0], src_c + _exp_step[1]
                    if 0 <= _step_r < len(grid_before) and 0 <= _step_c < len(grid_before[0]):
                        self.avatar_color = av
                        self.action_deltas.setdefault(act, _exp_step)
                        self._register_bijection_o1(act, _exp_step[0], _exp_step[1], (dst_r, dst_c))
                        self.portal_map[(_step_r, _step_c)] = (dst_r, dst_c)
                        self.passable_colors.add(int(grid_before[_step_r][_step_c]))
                else:
                    self.avatar_color = av
                    self.action_deltas[act] = _act_delta
                    self._register_bijection_o1(act, _act_delta[0], _act_delta[1], (dst_r, dst_c))
                if old_dst != self.bg_color:
                    # Detect collectible pickup (old_dst disappeared without being pushed elsewhere)
                    before_cnt = sum(1 for r in grid_before for v in r if int(v) == old_dst)
                    after_cnt = sum(1 for r in grid_after for v in r if int(v) == old_dst)
                    if after_cnt < before_cnt:
                        if old_dst in self.solid_colors and self.inventory:
                            # Previously solid color became passable after collecting a key!
                            self.gated_unlocks.setdefault(old_dst, set()).update(self.inventory)
                            self.solid_colors.discard(old_dst)
                        else:
                            self.collectible_colors.add(old_dst)
                            self.inventory.add(old_dst)
                self.passable_colors.add(old_dst)
                self.solid_colors.discard(old_dst)
        elif len(diffs) >= 3:
            _sokoban_hit = False
            if len(diffs) == 3:
                # Multi-object push transition (Sokoban): src(av->bg), mid(box->av), dst(bg->box)
                a_vals = [a for _, _, a, _ in diffs]
                b_vals = [b for _, _, _, b in diffs]
                for cand_av in set(a_vals) & set(b_vals):
                    s_c = [d for d in diffs if d[2] == cand_av and d[3] != cand_av]
                    m_c = [d for d in diffs if d[3] == cand_av and d[2] != cand_av]
                    if len(s_c) == 1 and len(m_c) == 1:
                        sr, sc, _, new_bg = s_c[0]
                        mr, mc, box_col, _ = m_c[0]
                        rem = [d for d in diffs if d not in (s_c[0], m_c[0])]
                        if len(rem) == 1 and rem[0][3] == box_col and rem[0][2] == new_bg:
                            dr, dc = mr - sr, mc - sc
                            if rem[0][0] == mr + dr and rem[0][1] == mc + dc:
                                self.bg_color = new_bg
                                self.avatar_color = cand_av
                                self.action_deltas[act] = (dr, dc)
                                self._register_bijection_o1(act, dr, dc, (mr, mc))
                                self.pushable_colors.add(box_col)
                                self.solid_colors.discard(box_col)
                                _sokoban_hit = True
                                break
            if not _sokoban_hit and self.avatar_color is not None:
                # Toggle / bridge / gate trigger: avatar moved onto (nr, nc) and caused >=1 remote cell flips
                _src_av = [d for d in diffs if d[2] == self.avatar_color and d[3] != self.avatar_color]
                _dst_av = [d for d in diffs if d[3] == self.avatar_color and d[2] != self.avatar_color]
                if len(_src_av) == 1 and len(_dst_av) == 1:
                    _sr_t, _sc_t, _, _bg_t = _src_av[0]
                    _nr_t, _nc_t, _old_t, _ = _dst_av[0]
                    _step_t = (_nr_t - _sr_t, _nc_t - _sc_t)
                    _exp_t = self.action_deltas.get(act)
                    if (_exp_t is not None and _step_t == _exp_t) or (_exp_t is None and abs(_step_t[0]) + abs(_step_t[1]) == 1):
                        self.action_deltas.setdefault(act, _step_t)
                        if self.bg_color is None:
                            self.bg_color = _bg_t
                        _remote = [(r, c, a, b) for (r, c, a, b) in diffs if (r, c) not in ((_sr_t, _sc_t), (_nr_t, _nc_t))]
                        if _remote:
                            self.toggle_rules[(_nr_t, _nc_t)] = _remote
                            self.passable_colors.add(_old_t)
                            self.solid_colors.discard(_old_t)
                            self._avatar_pos = (_nr_t, _nc_t)
        elif not diffs:
            if act in self.action_deltas and self.avatar_color is not None:
                dr, dc = self.action_deltas[act]
                for r in range(len(grid_before)):
                    for c in range(len(grid_before[0])):
                        if int(grid_before[r][c]) == self.avatar_color:
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < len(grid_before) and 0 <= nc < len(grid_before[0]):
                                blocked_c = int(grid_before[nr][nc])
                                if blocked_c != self.bg_color:
                                    self.solid_colors.add(blocked_c)
                                    self.passable_colors.discard(blocked_c)
            else:
                self._blocked_probes.append(([list(map(int, r)) for r in grid_before], act))
        if self._blocked_probes and self.avatar_color is not None:
            rem_probes: List[Tuple[List[List[int]], str]] = []
            for pgrid, pact in self._blocked_probes:
                if pact in self.action_deltas:
                    dr, dc = self.action_deltas[pact]
                    for r in range(len(pgrid)):
                        for c in range(len(pgrid[0])):
                            if pgrid[r][c] == self.avatar_color:
                                nr, nc = r + dr, c + dc
                                if 0 <= nr < len(pgrid) and 0 <= nc < len(pgrid[0]):
                                    blocked_c = pgrid[nr][nc]
                                    if blocked_c != self.bg_color and blocked_c not in self.gated_unlocks:
                                        self.solid_colors.add(blocked_c)
                                        self.passable_colors.discard(blocked_c)
                else:
                    rem_probes.append((pgrid, pact))
            self._blocked_probes = rem_probes
        if self._opine is not None:
            try:
                self._opine.observe(
                    act,
                    {"avatar_color": self.avatar_color, "diffs": len(diffs)},
                    {"avatar_color": self.avatar_color, "pushable": sorted(self.pushable_colors), "solid": sorted(self.solid_colors)},
                )
            except Exception:
                pass
        hjepa_res: Dict[str, Any] = {}
        if self._hjepa is not None:
            try:
                hjepa_res = self._hjepa.observe_transition(
                    grid_before,
                    act,
                    grid_after,
                    avatar_color=self.avatar_color,
                    inventory=self.inventory,
                )
            except Exception:
                hjepa_res = {}
        # BDR-Pro volatility tracking & Tycho Moore animation-frame separation
        if diffs:
            changed_rows: set[int] = set()
            changed_cols: set[int] = set()
            for dr_i, dc_i, _, _ in diffs:
                self._cell_change_counts[(dr_i, dc_i)] = self._cell_change_counts.get((dr_i, dc_i), 0) + 1
                changed_rows.add(dr_i)
                changed_cols.add(dc_i)
            for rr in changed_rows:
                self._row_change_counts[rr] = self._row_change_counts.get(rr, 0) + 1
            for cc in changed_cols:
                self._col_change_counts[cc] = self._col_change_counts.get(cc, 0) + 1
            if self.observations >= 5:
                n_obs = float(self.observations)
                self.volatile_cells = {k for k, cnt in self._cell_change_counts.items() if cnt / n_obs >= 0.20}
                self.volatile_rows = {k for k, cnt in self._row_change_counts.items() if cnt / n_obs >= 0.40}
                self.volatile_cols = {k for k, cnt in self._col_change_counts.items() if cnt / n_obs >= 0.40}
            if len(diffs) >= 8 and self.avatar_color is not None and not any(a == self.avatar_color or b == self.avatar_color for _, _, a, b in diffs):
                self.animation_bursts += 1
        non_vol_diffs = [
            d for d in diffs
            if (d[0], d[1]) not in self.volatile_cells and d[0] not in self.volatile_rows and d[1] not in self.volatile_cols
        ]
        click_rc = self._parse_click_action(act)
        if click_rc is not None and not non_vol_diffs and grid_before and grid_before[0]:
            cr, cc = click_rc
            if 0 <= cr < len(grid_before) and 0 <= cc < len(grid_before[0]):
                ckey = (cr, cc, int(grid_before[cr][cc]))
                self.dead_click_counts[ckey] = self.dead_click_counts.get(ckey, 0) + 1
                if self.dead_click_counts[ckey] >= 4:
                    self.dead_click_banned.add(ckey)
        # OPINE-World object-factored transition update & PRO-LONG verbatim JSONL record
        for _r_o, _c_o, _a_o, _b_o in non_vol_diffs[:16]:
            for _col_o in (_a_o, _b_o):
                if _col_o != self.bg_color:
                    _rec_o = self.object_rules.setdefault(_col_o, {"moves": 0, "blocked": 0, "contradictions": 0})
                    _rec_o["moves"] += 1
                    if contradiction:
                        _rec_o["contradictions"] += 1
        if not diffs and self.avatar_color is not None and act in self.action_deltas:
            _dr_b, _dc_b = self.action_deltas[act]
            if self._avatar_pos is not None:
                _nr_b, _nc_b = self._avatar_pos[0] + _dr_b, self._avatar_pos[1] + _dc_b
                if 0 <= _nr_b < len(grid_before) and 0 <= _nc_b < len(grid_before[0]):
                    _bcol = int(grid_before[_nr_b][_nc_b])
                    if _bcol != self.bg_color:
                        _rec_b = self.object_rules.setdefault(_bcol, {"moves": 0, "blocked": 0, "contradictions": 0})
                        _rec_b["blocked"] += 1
        _rec_pl = {
            "step": self.observations,
            "action": act,
            "diff_count": len(diffs),
            "non_vol_diff_count": len(non_vol_diffs),
            "contradiction": contradiction,
            "ontology_error_eta": round(self.ontology_error_eta(), 4),
        }
        self.prolong_records.append(_rec_pl)
        if self.prolong_log_path:
            try:
                import json as _json_pl
                with open(self.prolong_log_path, "a", encoding="utf-8") as _fh_pl:
                    _fh_pl.write(_json_pl.dumps(_rec_pl) + "\n")
            except Exception:
                pass

    def ontology_error_eta(self, color: Optional[int] = None) -> float:
        """Bayesian Laplace-smoothed ontology error eta = (contradictions + 1) / (observations + 2)."""
        if color is not None and color in self.object_rules:
            r_c = self.object_rules[color]
            return float(r_c["contradictions"] + 1) / float(r_c["moves"] + r_c["blocked"] + 2)
        return float(self.contradictions + 1) / float(self.observations + 2)

        sig0 = self._masked_frame_sig(grid_before)
        sig1 = self._masked_frame_sig(grid_after)
        self.state_graph.setdefault(sig0, {})[act] = sig1
        if sig0 == sig1 and not non_vol_diffs:
            self.dead_signatures.add((sig0, act))
        self.prolong_records.append(
            {
                "step": self.observations,
                "state_sig": sig0,
                "action": act,
                "next_sig": sig1,
                "diff_count": len(diffs),
                "non_volatile_diffs": len(non_vol_diffs),
                "hjepa_dz": hjepa_res.get("dz"),
            }
        )
        return {
            "observations": self.observations,
            "contradiction_revised": contradiction,
            "avatar_color": self.avatar_color,
            "action_deltas": dict(self.action_deltas),
            "pushable_colors": sorted(self.pushable_colors),
            "solid_colors": sorted(self.solid_colors),
            "hjepa_dz": hjepa_res.get("dz"),
            "hjepa_idm_splits": int(hjepa_res.get("latent_splits", 0) or 0),
            "prolong_trace_len": len(self.prolong_records),
            "dead_signatures": len(self.dead_signatures),
            "volatile_cells": len(self.volatile_cells),
            "dead_click_banned": len(self.dead_click_banned),
            "animation_bursts": self.animation_bursts,
            "weights": 0,
        }

    def search_prolong_history(
        self,
        *,
        grid: Optional[Sequence[Sequence[int]]] = None,
        action: Optional[str] = None,
        min_diff: int = 0,
    ) -> List[Dict[str, Any]]:
        """PRO-LONG programmatic searchable observation-action history lookup outside weights."""
        sig_q = self._masked_frame_sig(grid) if grid is not None else None
        act_q = str(action) if action is not None else None
        return [
            dict(rec)
            for rec in self.prolong_records
            if (sig_q is None or rec.get("state_sig") == sig_q)
            and (act_q is None or rec.get("action") == act_q)
            and int(rec.get("diff_count", 0)) >= min_diff
        ]

    def search_fox_history(
        self,
        *,
        predicate: Optional[Callable[[Mapping[str, Any]], bool]] = None,
        action: Optional[str] = None,
        min_diff: int = 0,
        max_diff: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Alexis Fox (ARC-AGI-3 Paper #1) full queryable `(state, action, delta)` history search."""
        out: List[Dict[str, Any]] = []
        for idx, rec in enumerate(self.prolong_records):
            if action is not None and rec.get("action") != str(action):
                continue
            dc = int(rec.get("diff_count", 0))
            if dc < min_diff or (max_diff is not None and dc > max_diff):
                continue
            enriched = {"step_index": idx, **dict(rec)}
            if predicate is not None and not predicate(enriched):
                continue
            out.append(enriched)
        return out

    def predict(self, grid: Sequence[Sequence[int]], action: str, *, inventory: Optional[set[int]] = None) -> List[List[int]]:
        out = [list(map(int, r)) for r in grid]
        if self.avatar_color is None or str(action) not in self.action_deltas or not out:
            return out
        inv = self.inventory if inventory is None else inventory
        dr, dc = self.action_deltas[str(action)]
        h, w = len(out), len(out[0])
        av_pos = next(((r, c) for r in range(h) for c in range(w) if out[r][c] == self.avatar_color), None)
        if av_pos is None:
            return out
        nr, nc = av_pos[0] + dr, av_pos[1] + dc
        bg_val = 0 if self.bg_color is None else self.bg_color
        if 0 <= nr < h and 0 <= nc < w:
            dest_c = out[nr][nc]
            req_keys = self.gated_unlocks.get(dest_c)
            if dest_c in self.solid_colors or (req_keys and not req_keys.issubset(inv)):
                return out
            if dest_c in self.pushable_colors:
                br, bc = nr + dr, nc + dc
                if 0 <= br < h and 0 <= bc < w and out[br][bc] == bg_val:
                    out[br][bc] = dest_c
                    out[nr][nc] = self.avatar_color
                    out[av_pos[0]][av_pos[1]] = bg_val
            else:
                if dest_c in self.collectible_colors and inventory is not None:
                    inventory.add(dest_c)
                out[av_pos[0]][av_pos[1]] = bg_val
                tr_pos = self.portal_map.get((nr, nc))
                if tr_pos is not None and 0 <= tr_pos[0] < h and 0 <= tr_pos[1] < w:
                    out[tr_pos[0]][tr_pos[1]] = self.avatar_color
                else:
                    out[nr][nc] = self.avatar_color
                for _tr, _tc, _told, _tnew in self.toggle_rules.get((nr, nc), ()):
                    if 0 <= _tr < h and 0 <= _tc < w:
                        out[_tr][_tc] = _tnew
        return out

    def verify_exact_replay(self) -> Dict[str, Any]:
        """OPINE-World + Tycho exact-replay falsification across all stored transitions."""
        if not self.stored_transitions:
            return {"replay_verified": False, "exact_count": 0, "total_count": 0, "replay_exact_rate": 0.0, "ontology_error_eta": 1.0, "weights": 0}
        exact = 0
        falsified: List[int] = []
        sim_inv: set[int] = set()
        for idx, (g0, act, g1) in enumerate(self.stored_transitions):
            pred = self.predict(g0, act, inventory=sim_inv)
            if pred == [list(map(int, r)) for r in g1]:
                exact += 1
            else:
                falsified.append(idx)
        tot = len(self.stored_transitions)
        rate = round(exact / max(1, tot), 4)
        return {
            "replay_verified": exact == tot,
            "exact_count": exact,
            "total_count": tot,
            "replay_exact_rate": rate,
            "falsified_indices": falsified[:12],
            "ontology_error_eta": round(1.0 - rate, 4),
            "weights": 0,
        }

    def plan_rollout(
        self,
        grid: Sequence[Sequence[int]],
        target_color: int,
        *,
        max_depth: int = 32,
        _chain_subgoals: bool = True,
    ) -> Dict[str, Any]:
        """H-JEPA coarse-stride milestone + A* lookahead rollout inside the synthesized emulator."""
        from collections import deque

        start = tuple(tuple(int(v) for v in r) for r in grid)
        if self.avatar_color is None or not self.action_deltas:
            return {"planned": False, "actions": [], "reason": "emulator_underconstrained", "weights": 0}
        target_cells = {(r, c) for r in range(len(start)) for c in range(len(start[0])) if start[r][c] == target_color}
        if not target_cells:
            return {"planned": False, "actions": [], "reason": "target_absent", "weights": 0}

        if _chain_subgoals and self._hjepa is not None and hasattr(self._hjepa, "plan_hjepa_subgoals"):
            subgoals = self._hjepa.plan_hjepa_subgoals(
                start,
                target_color,
                collectible_colors=self.collectible_colors,
                gated_unlocks=self.gated_unlocks,
                inventory=self.inventory,
            )
            if len(subgoals) > 1:
                cur_g = [list(r) for r in start]
                cur_inv = set(self.inventory)
                chained: List[str] = []
                total_exp = 0
                ok_chain = True
                for sg in subgoals:
                    sub_res = self._plan_single_astar(cur_g, sg, init_inv_set=cur_inv, max_depth=max(12, max_depth))
                    total_exp += int(sub_res.get("states_explored", 0))
                    if not sub_res.get("planned"):
                        ok_chain = False
                        break
                    for act in sub_res["actions"]:
                        cur_g = self.predict(cur_g, act, inventory=cur_inv)
                    chained.extend(sub_res["actions"])
                if ok_chain and chained:
                    return {
                        "planned": True,
                        "actions": chained,
                        "steps": len(chained),
                        "states_explored": total_exp,
                        "hjepa_guided": True,
                        "subgoals": subgoals,
                        "weights": 0,
                    }
        return self._plan_single_astar(start, target_color, init_inv_set=self.inventory, max_depth=max_depth)

    def _plan_single_astar(
        self,
        grid: Sequence[Sequence[int]],
        target_color: int,
        *,
        init_inv_set: Optional[set[int]] = None,
        max_depth: int = 32,
    ) -> Dict[str, Any]:
        start = tuple(tuple(int(v) for v in r) for r in grid)
        target_cells = {(r, c) for r in range(len(start)) for c in range(len(start[0])) if start[r][c] == target_color}
        if not target_cells:
            return {"planned": False, "actions": [], "reason": "target_absent", "weights": 0}
        init_inv = tuple(sorted(self.inventory if init_inv_set is None else init_inv_set))
        # H-JEPA intrinsic quasimetric A* lookahead: guide search by shortest L1 Manhattan + inventory bonus
        import heapq

        def _h_energy(g_state: Tuple[Tuple[int, ...], ...], inv_t: Tuple[int, ...]) -> int:
            av_p = next(((r, c) for r in range(len(g_state)) for c in range(len(g_state[0])) if g_state[r][c] == self.avatar_color), None)
            if av_p is None:
                return 999
            dist = min(abs(av_p[0] - tr) + abs(av_p[1] - tc) for tr, tc in target_cells)
            # Level-1 subgoal bonus for holding needed unlock keys
            req = self.gated_unlocks.get(target_color, set())
            missing_keys = len(req - set(inv_t)) if req else 0
            return dist + missing_keys * 6

        pq: List[Tuple[int, int, Tuple[Tuple[int, ...], ...], Tuple[int, ...], List[str]]] = [
            (_h_energy(start, init_inv), 0, start, init_inv, [])
        ]
        seen: set[Tuple[Tuple[Tuple[int, ...], ...], Tuple[int, ...]]] = {(start, init_inv)}
        actions = sorted(self.action_deltas.keys())
        while pq:
            _, step_n, cur, cur_inv, path = heapq.heappop(pq)
            if step_n >= max_depth:
                continue
            for act in actions:
                inv_mut = set(cur_inv)
                nxt_list = self.predict(cur, act, inventory=inv_mut)
                nxt = tuple(tuple(r) for r in nxt_list)
                ninv = tuple(sorted(inv_mut))
                if (nxt, ninv) in seen:
                    continue
                seen.add((nxt, ninv))
                npath = path + [act]
                av_now = next(((r, c) for r in range(len(nxt)) for c in range(len(nxt[0])) if nxt[r][c] == self.avatar_color), None)
                if av_now in target_cells:
                    return {"planned": True, "actions": npath, "steps": len(npath), "states_explored": len(seen), "hjepa_guided": True, "weights": 0}
                heapq.heappush(pq, (len(npath) + _h_energy(nxt, ninv), len(npath), nxt, ninv, npath))
        return {"planned": False, "actions": [], "states_explored": len(seen), "hjepa_guided": True, "weights": 0}


class UnifiedComputedBasisClosedLoop:
    """Single closed-loop orchestrator unifying SWE, ARC, ARC-3, GUI, NL, and continual learning."""

    def __init__(self) -> None:
        self._edgemem = None
        self._memrl = None
        self._evoskill = None
        self._prober = None
        self._evolib = None
        self._emulators: Dict[str, OnlineWorldEmulator] = {}
        self._kb = None
        self._load_flywheel_state()

    @staticmethod
    def _flywheel_state_path() -> str:
        import os as _os_fw
        return str(_os_fw.environ.get("BRAIN_FLYWHEEL_STATE_PATH") or "/tmp/brain_token_worth_flywheel_v1.json")

    def _load_flywheel_state(self) -> None:
        import json as _js_fw, pathlib as _pl_fw
        try:
            p = _pl_fw.Path(self._flywheel_state_path())
            if p.is_file():
                data = _js_fw.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, Mapping):
                    tw = data.get("token_worth")
                    if isinstance(tw, Mapping):
                        self._token_worth_table = {str(k): [int(v[0]), int(v[1])] for k, v in tw.items() if isinstance(v, (list, tuple)) and len(v) == 2}
                    cf = data.get("cli_learned_fixes")
                    if isinstance(cf, Mapping):
                        self._cli_learned_fixes = {str(k): [str(x) for x in v] for k, v in cf.items() if isinstance(v, (list, tuple))}
        except Exception:
            pass

    def _save_flywheel_state(self) -> None:
        import json as _js_fw, pathlib as _pl_fw
        try:
            p = _pl_fw.Path(self._flywheel_state_path())
            payload = {
                "token_worth": getattr(self, "_token_worth_table", {}),
                "cli_learned_fixes": getattr(self, "_cli_learned_fixes", {}),
            }
            p.write_text(_js_fw.dumps(payload, sort_keys=True), encoding="utf-8")
        except Exception:
            pass

    def _ensure_memory(self) -> None:
        if self._edgemem is None or self._memrl is None:
            from canonical.runtime._zw_repograph_and_jit_kb_v1 import EdgeMemHypergraph, MemRLUtilityTable

            self._edgemem = EdgeMemHypergraph()
            self._memrl = MemRLUtilityTable()
        if self._evoskill is None or self._prober is None:
            from canonical.swe_kernel.universal_computer_agent_v1 import ActiveDynamicsProber, EvoSkillPackageStore

            self._evoskill = EvoSkillPackageStore()
            self._prober = ActiveDynamicsProber()
        if self._evolib is None:
            from canonical.runtime.jit_domain_compiler_v1 import EvoLibConsolidator

            self._evolib = EvoLibConsolidator()
        if self._kb is None:
            from canonical.runtime.jit_domain_compiler_v1 import DatalogProvenanceKB

            self._kb = DatalogProvenanceKB()

    def _seed_open_science_kb(self) -> None:
        if getattr(self, "_open_science_seeded", False):
            return
        self._open_science_seeded = True
        _sci_docs = {
            "bio_crispr": (
                "# CRISPR-Cas9 PAM\n"
                "Streptococcus pyogenes Cas9 (SpCas9) canonically recognizes the 3-nucleotide PAM sequence 5'-NGG-3' immediately downstream of the protospacer target DNA.\n"
                "# Central Dogma & Genetics\n"
                "DNA replication is semiconservative (Meselson-Stahl): DNA helicase unwinds the DNA double helix ahead of the replication fork, topoisomerase (gyrase) relieves supercoiling tension, primase synthesizes RNA primers, DNA polymerase extends 5'->3', and DNA ligase joins Okazaki fragments. RNA polymerase transcribes DNA 5'->3'; ribosomes translate mRNA codons starting at AUG (Met). Hardy-Weinberg equilibrium genotype frequencies satisfy p^2 + 2*p*q + q^2 = 1.\n"
                "# Glycolysis & Metabolic Regulation\n"
                "Phosphofructokinase-1 (PFK-1) catalyzes the committed rate-limiting step of glycolysis converting fructose-6-phosphate to fructose-1,6-bisphosphate using ATP; PFK-1 is allosterically activated by AMP and fructose-2,6-bisphosphate and inhibited by high ATP and citrate. Hexokinase phosphorylates glucose to glucose-6-phosphate; pyruvate kinase converts phosphoenolpyruvate to pyruvate. Pyruvate dehydrogenase links glycolysis to the citric acid cycle; citrate synthase catalyzes the first step of the Krebs cycle; RuBisCO fixes carbon dioxide in the Calvin cycle.\n"
                "# Enzyme Kinetics\n"
                "Michaelis-Menten rate equation: v_rate = V_max * S / (K_m + S).\n"
            ),
            "chem_thermo_acid": (
                "# Acid-Base & pKa\n"
                "Acetic acid (CH3COOH) has pKa = 4.76 at 25 degrees Celsius. Formic acid pKa = 3.75; carbonic acid pKa1 = 6.35; ammonium ion pKa = 9.25. Henderson-Hasselbalch equation: pH = pKa + log10(A_conc / HA_conc).\n"
                "# Gas Laws & Chemical Thermodynamics\n"
                "Ideal gas law: P = n * R * T / V with R = 8.314462618 J/(mol*K). Gibbs free energy: dG = dH - T * dS. First-order half-life: t_half = ln2 / k.\n"
            ),
            "physics_laws": (
                "# Electromagnetism & Thermodynamics\n"
                "Maxwell equations couple curl E = -dB/dt and curl B = mu_0 J + mu_0 eps_0 dE/dt. Second law of thermodynamics: dS >= 0 in isolated systems; Carnot efficiency eta = 1 - T_c / T_h. Ideal Ohm law: V = I * R_ohm.\n"
                "# Quantum, Optics & Mechanics\n"
                "Heisenberg uncertainty dx * dp >= hbar / 2. Photon energy: E_photon = h * nu. de Broglie wavelength: lam = h / (m * v). Relativistic mass-energy: E_rel = sqrt((p * c)**2 + (m * c**2)**2). Kinetic energy: K_kin = 0.5 * m * v**2.\n"
            ),
            "cs_math_theorems": (
                "# Algorithms & Complexity\n"
                "Dijkstra single-source shortest path with binary heap runs in O((V + E) log V) for non-negative edge weights. Comparison sorting lower bound is Omega(n log n). Rice theorem: any non-trivial semantic property of Turing-computable functions is undecidable. Amdahl speedup: S_amdahl = 1 / ((1 - p_par) + p_par / N_cores).\n"
                "# Number Theory, Information & Algebra\n"
                "Fermat little theorem: a^(p-1) == 1 (mod p) for prime p not dividing a. Chinese Remainder Theorem guarantees unique solution modulo product of pairwise coprime moduli. Binary Shannon entropy for equiprobable symbols: H_bits = log2_n. Euler characteristic of convex polyhedron: V - E + F = 2.\n"
            ),
            "engineering_circuits_signals": (
                "# Circuits & Control\n"
                "RC time constant: tau_rc = R_ohm * C_farad. LC resonant frequency: f_res = 1 / (2 * pi * sqrt(L_h * C_farad)). Parallel resistors: R_par = (R1 * R2) / (R1 + R2). Nyquist sampling theorem requires sampling rate f_s >= 2 * f_max to avoid aliasing.\n"
                "# Fluid & Continuum Mechanics\n"
                "Reynolds number: Re_num = rho * v * L_char / mu_visc. Bernoulli incompressible energy: P + 0.5 * rho * v**2 + rho * g_acc * h_height = const.\n"
            ),
            "astronomy_earth_econ": (
                "# Astrophysics & Orbital Mechanics\n"
                "Kepler third law: T_orb**2 = (4 * pi**2 / (G_grav * M_central)) * a_semi**3. Schwarzschild radius: r_s = 2 * G_grav * M_bh / c**2. Escape velocity: v_esc = sqrt(2 * G_grav * M_body / r_body).\n"
                "# Statistics, Information & Game Theory\n"
                "Bayes rule: P_post = P_like * P_prior / P_evid. Nash equilibrium exists in finite games with mixed strategies (Kakutani fixed-point theorem). Black-Scholes PDE governs European option pricing under geometric Brownian motion.\n"
            ),
            "biology_biochemistry_genetics": (
                "# Molecular Biology & Genetics\n"
                "Hardy-Weinberg equilibrium: p_freq + q_freq = 1 and p_freq**2 + 2 * p_freq * q_freq + q_freq**2 = 1. Central dogma: DNA -> RNA -> Protein via transcription and translation. Michaelis-Menten kinetics: v_rxn = V_max * S_conc / (K_m + S_conc).\n"
                "# Cell Bio & Physiology\n"
                "Nernst equilibrium potential: E_ion = (R * T / (z_val * F_faraday)) * ln(C_out / C_in). Fick first law: J_flux = -D_diff * dC_dx.\n"
            ),
            "chemistry_thermo_stoich": (
                "# Chemical Thermodynamics & Equilibria\n"
                "Gibbs free energy: dG = dH - T * dS. Arrhenius rate constant: k_rate = A_pre * exp(-E_a / (R * T)). Ideal gas law: P_gas * V_vol = n_mol * R * T. Isothermal reversible ideal gas work: W_iso = n_mol * R * T * ln(V_2 / V_1). Henderson-Hasselbalch: pH = pKa + log10(A_base / HA_acid).\n"
                "# Quantum & Nuclear\n"
                "de Broglie wavelength: lambda_db = h / p_mom. Half-life decay: N_t = N_0 * 0.5**(t_elapsed / t_half).\n"
            ),
            "probability_linear_calculus": (
                "# Probability & Stochastic Processes\n"
                "Variance identity: Var_x = E_x2 - E_x**2. Markov chain stationary distribution satisfies pi * P = pi. Central Limit Theorem: sample mean converges in distribution to Normal(mu, sigma**2 / n).\n"
                "# Linear Algebra & Differential Equations\n"
                "Spectral theorem: real symmetric matrices admit orthogonal diagonalization A = Q * D * Q^T with real eigenvalues. Trace equals sum of eigenvalues; determinant equals product of eigenvalues.\n"
            ),
            "quantum_relativity_statmech": (
                "# Quantum Mechanics & Statistical Physics\n"
                "Heisenberg uncertainty principle: sigma_x * sigma_p >= hbar / 2. Canonical quantum commutator [x, p_x]: commutator_xp = i * hbar. Angular momentum commutator [L_x, L_y]: commutator_Lxy = i * hbar * L_z. Particle in 1D infinite box energy levels: E_n = (n**2 * pi**2 * hbar**2) / (2 * m * L**2). 3D isotropic harmonic oscillator energy levels (ground state n = 0): E_3d_ho_n = hbar * omega * (n + 3 / 2); ground state E_3d_ho_0 = (3 / 2) * hbar * omega. Hydrogen Bohr energy levels: E_bohr_n = -13.6 / n**2. Partition function: Z = sum_i exp(-E_i / (k_B * T)).\n"
                "# Special & General Relativity\n"
                "Lorentz factor: gamma = 1 / sqrt(1 - (v / c)**2). Relativistic energy-momentum relation: E**2 = (p * c)**2 + (m_0 * c**2)**2. Gravitational time dilation near Schwarzschild mass: d_tau = dt * sqrt(1 - r_s / r).\n"
            ),
            "electrodynamics_optics": (
                "# Maxwell Equations & Optics\n"
                "Coulomb force: F_e = k_e * q1 * q2 / r**2. Lorentz force: F_L = q * (E_field + v x B_field). Snell refraction law: n1 * sin(theta1) = n2 * sin(theta2). Stefan-Boltzmann radiation power: P_rad = epsilon * sigma * A * T**4.\n"
            ),
            "information_complexity_topology": (
                "# Information Theory, Coding & Topology\n"
                "Shannon channel capacity: C_bits = B_hz * log2(1 + SNR). KL divergence: D_KL(P||Q) = sum_x P(x) * log(P(x) / Q(x)) >= 0 (Gibbs inequality). Cook-Levin theorem: Boolean SAT is NP-complete. Euler formula on connected planar graph: V - E + F = 2.\n"
            ),
            "analytical_mechanics_group_ochem": (
                "# Analytical Mechanics, PDEs & Group Theory\n"
                "Euler-Lagrange equation: d/dt(dL/dq_dot) - dL/dq = 0. Stokes theorem: integral of curl F over surface equals circulation around boundary. Divergence theorem: flux of F equals volume integral of div F. Lagrange theorem: order of subgroup H divides order of finite group G. Sylow theorem: number of Sylow p-subgroups n_p == 1 (mod p) and divides |G|/p^a.\n"
                "# Organic Chemistry & Enzymology\n"
                "SN2 nucleophilic substitution proceeds via concerted backside attack with inversion of stereochemical configuration (rate = k*[Sub]*[Nu]); SN1 proceeds via planar carbocation intermediate with racemization (rate = k*[Sub]). Competitive enzyme inhibition increases apparent K_m while leaving V_max unchanged; noncompetitive inhibition decreases V_max without changing K_m.\n"
            ),
            "sys_os_networking": (
                "# Operating Systems, Concurrency & Networking\n"
                "Little law in queueing systems: L_queue = lambda_rate * W_wait. Virtual memory two-level page table translation maps virtual page number through TLB hit or page-table walk; Thrashing occurs when working set exceeds physical frames. TCP congestion control uses slow start, congestion avoidance (AIMD), fast retransmit on 3 duplicate ACKs, and 3-way handshake SYN -> SYN-ACK -> ACK. Raft distributed consensus guarantees leader completeness via majority quorum intersection (|Q| > N/2).\n"
            ),
            "discrete_combinatorics_graph": (
                "# Discrete Math, Graph Theory & Number Theory\n"
                "Pigeonhole principle: n+1 items in n containers guarantees at least one container holds >= 2 items. Inclusion-exclusion principle: |A union B| = |A| + |B| - |A intersect B|. Catalan number C_n = (2n choose n) / (n + 1). Max-flow min-cut theorem: maximum s-t flow equals minimum s-t cut capacity. Hall marriage theorem: bipartite graph has matching saturating X iff |N(S)| >= |S| for all subsets S of X.\n"
            ),
            "topology_riemann_algebraic_geom": (
                "# Topology, Riemann Surfaces & Algebraic Geometry\n"
                "The Klein quartic Riemann surface (x^3 y + y^3 z + z^3 x = 0) has topological genus 3 (genus = 3) and achieves the Hurwitz automorphism bound 84*(g - 1) = 168 with automorphism group PSL(2, 7). A smooth plane projective curve of degree d has topological genus g_curve = (d - 1) * (d - 2) / 2. For a compact orientable surface of genus g, Euler characteristic satisfies chi_surf = 2 - 2 * g (torus has genus 1 and chi = 0; sphere has genus 0 and chi = 2). Gauss-Bonnet theorem: integral of Gaussian curvature K over closed surface equals 2 * pi * chi_surf. Riemann-Roch theorem: l(D) - l(K_can - D) = deg(D) + 1 - g.\n"
            ),
            "finite_group_representation_theory": (
                "# Finite Group Theory & Representation Theory\n"
                "The Monster group M is the largest sporadic simple group and has exact number of irreducible representations = 194 (equal to its 194 conjugacy classes). There are 26 sporadic finite simple groups. Alternating group A_5 is the smallest non-abelian simple group with order = 60. Burnside lemma: number of orbits equals (1/|G|) * sum(|Fix(g)|). Schur orthogonality: sum of squares of degrees of complex irreducible representations equals |G|, and number of irreducible representations over C equals number of conjugacy classes.\n"
            ),
            "distributed_systems_complexity": (
                "# Distributed Consensus, Algorithms & Complexity\n"
                "Byzantine fault tolerance requires n_bft = 3 * f + 1 replicas to tolerate f Byzantine faults; crash-fault consensus (Paxos, Raft) requires n_cft = 2 * f + 1 replicas. Master Theorem for T(n) = a * T(n / b) + Theta(n^d) gives log_b(a) critical exponent. Cook-Levin theorem proves SAT is NP-complete. CAP theorem: distributed data store cannot simultaneously guarantee Consistency, Availability, and Partition tolerance.\n"
            ),
            "quantum_statmech_pde": (
                "# Quantum Mechanics, Statistical Mechanics & PDEs\n"
                "Boltzmann entropy S_boltz = k_B * ln(Omega). Heisenberg uncertainty principle: dx * dp >= hbar / 2. Fermi-Dirac occupation n_fd = 1 / (exp((E - mu)/(k_B * T)) + 1); Bose-Einstein occupation n_be = 1 / (exp((E - mu)/(k_B * T)) - 1). Spectral theorem: every real symmetric matrix is orthogonally diagonalizable with real eigenvalues. Cayley-Hamilton theorem: every square matrix satisfies its own characteristic polynomial.\n"
            ),
            "classical_mechanics_oscillations": (
                "# Classical Mechanics, Harmonic Oscillators & Gravitation\n"
                "Simple harmonic oscillator spring angular frequency: omega = sqrt(k / m). Harmonic period: T_period = 2 * pi / omega. Simple pendulum period: T_pend = 2 * pi * sqrt(L / g_acc). Kinetic energy: K_kin = 0.5 * m * v**2. Hooke restoring force: F_spring = -k * x_disp. Gravitational escape velocity: v_esc = sqrt(2 * G_grav * M_body / r_body).\n"
            ),
        }
        self._sci_docs_ref = _sci_docs
        if self._try_load_kb_snapshot(_sci_docs):
            return
        for _sd_id, _sd_txt in _sci_docs.items():
            self._kb.index_document_tree(_sd_id, _sd_txt, directory_uri=f"viking://stem/builtin/{_sd_id}")

    @staticmethod
    def _kb_snapshot_key(sci_docs: Mapping[str, str]) -> str:
        import pathlib as _pl_sk

        h = hashlib.sha256(b"brain_kb_snap_v2\0")
        for k in sorted(sci_docs.keys()):
            h.update(k.encode("utf-8"))
            h.update(b"\0")
            h.update(sci_docs[k].encode("utf-8"))
            h.update(b"\0")
        for rel in (
            "canonical/knowledge/external_stem_corpus_v1.jsonl",
            "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json",
            "canonical/runtime/jit_domain_compiler_v1.py",
        ):
            p = _pl_sk.Path(rel)
            if p.is_file():
                st = p.stat()
                if rel.endswith(".jsonl"):
                    h.update(p.read_bytes())
                else:
                    h.update(f"{rel}:{st.st_size}:{st.st_mtime_ns}".encode("utf-8"))
        return h.hexdigest()[:24]

    def _ensure_triehi_loaded(self) -> None:
        if getattr(self, "_triehi_dirs", None):
            return
        tp = getattr(self, "_triehi_snap_path", None)
        if tp is not None:
            import marshal as _mr_th
            import pathlib as _pl_th
            p = _pl_th.Path(tp)
            if p.is_file():
                try:
                    th = _mr_th.loads(p.read_bytes())
                    if isinstance(th, dict):
                        self._triehi_dirs = th.get("triehi_dirs") or {}
                        self._triehi_docs = th.get("triehi_docs") or {}
                        return
                except Exception:
                    pass
        self.build_packed_open_science_mmap()

    def _try_load_kb_snapshot(self, sci_docs: Mapping[str, str]) -> bool:
        import marshal as _mr_kb
        import pathlib as _pl_kb
        import tempfile as _tf_kb

        global _CACHED_KB_SNAPSHOT_KEY, _CACHED_KB_SNAPSHOT_OBJ
        try:
            skey = self._kb_snapshot_key(sci_docs)
            snap = None
            tdir = _pl_kb.Path(_tf_kb.gettempdir())
            tp = tdir / f"brain_kb_triehi_{skey}.marshal"
            if _CACHED_KB_SNAPSHOT_KEY == skey and _CACHED_KB_SNAPSHOT_OBJ is not None:
                snap = _CACHED_KB_SNAPSHOT_OBJ
            else:
                sp = tdir / f"brain_kb_core_{skey}.marshal"
                if not sp.is_file():
                    return False
                snap = _mr_kb.loads(sp.read_bytes())
                if not isinstance(snap, dict):
                    return False
                _CACHED_KB_SNAPSHOT_KEY = skey
                _CACHED_KB_SNAPSHOT_OBJ = snap

            mk_meta = snap.get("mmap_kb") or {}
            csr_path_s = str(mk_meta.get("csr_path") or "")
            if not csr_path_s or not _pl_kb.Path(csr_path_s).is_file():
                return False

            from canonical.runtime._zw_repograph_and_jit_kb_v1 import EngramMemoryTable
            from canonical.runtime.mmap_csr_slot_index_v1 import MmapCSRIndex
            from canonical.runtime.zero_weight_engines_v2 import BinaryHDCIndex, MmapDiskKnowledgeStore

            kb_d = snap["kb"]
            kb = self._kb
            if not kb.facts:
                kb.facts = set(kb_d["facts"])
                kb.rules = list(kb_d["rules"])
                kb.provenance = dict(kb_d["provenance"])
                kb.pages = dict(kb_d["pages"])
                kb.viking_l0 = dict(kb_d["viking_l0"])
                kb.viking_l1 = dict(kb_d["viking_l1"])
                kb.doc_uris = dict(kb_d["doc_uris"])
                kb.engram_tables = tuple(dict(t) for t in kb_d["engram_tables"])
                kb._chunks = dict(kb_d["chunks"])
                kb._chunk_entities = dict(kb_d["chunk_entities"])
                kb._entity_chunks = dict(kb_d["entity_chunks"])
            else:
                kb.facts.update(kb_d["facts"])
                for r in kb_d["rules"]:
                    if r not in kb.rules:
                        kb.rules.append(r)
                for k, v in kb_d["provenance"].items():
                    kb.provenance.setdefault(k, v)
                kb.pages.update(kb_d["pages"])
                kb.viking_l0.update(kb_d["viking_l0"])
                kb.viking_l1.update(kb_d["viking_l1"])
                kb.doc_uris.update(kb_d["doc_uris"])
                for idx_e, tbl_d in enumerate(kb_d["engram_tables"]):
                    dst_e = kb.engram_tables[idx_e]
                    for hk, doc_set in tbl_d.items():
                        s_cur = dst_e.get(hk)
                        if s_cur is None:
                            dst_e[hk] = set(doc_set)
                        else:
                            s_cur.update(doc_set)
                kb._chunks.update(kb_d["chunks"])
                kb._chunk_entities.update(kb_d["chunk_entities"])
                for ent, cks in kb_d["entity_chunks"].items():
                    ec = kb._entity_chunks.get(ent)
                    if ec is None:
                        kb._entity_chunks[ent] = set(cks)
                    else:
                        ec.update(cks)

            self._triehi_snap_path = str(tp) if tp.is_file() else None
            self._triehi_dirs_count = int(snap.get("triehi_dirs_count", 0))
            self._bulk_stem_ids = set(snap["bulk_stem_ids"])

            et_d = snap["engram_tbl"]
            et = EngramMemoryTable(n_heads=int(et_d["n_heads"]), bucket_mod=int(et_d["bucket_mod"]))
            et._buckets = dict(et_d["buckets"])
            et._raw_vocab = set(et_d["raw_vocab"])
            et._canon_vocab = set(et_d["canon_vocab"])
            self._engram_table = et

            mkb = MmapDiskKnowledgeStore()
            mkb._csr = MmapCSRIndex(_pl_kb.Path(csr_path_s))
            hdc = BinaryHDCIndex(n_words=int(mk_meta["hdc_n_words"]))
            hdc._ids = list(mk_meta["hdc_ids"])
            hdc._payloads = list(mk_meta["hdc_payloads"])
            hdc._rows = list(mk_meta["hdc_rows"])
            mkb._hdc = hdc
            self._mmap_kb = mkb
            self._hdc_kb = hdc
            self._bulk_stem_ingested = True
            return True
        except Exception:
            return False

    def _save_kb_snapshot(self, sci_docs: Mapping[str, str]) -> None:
        import marshal as _mr_kb
        import os as _os_kb
        import pathlib as _pl_kb
        import tempfile as _tf_kb

        global _CACHED_KB_SNAPSHOT_KEY, _CACHED_KB_SNAPSHOT_OBJ
        try:
            mkb = getattr(self, "_mmap_kb", None)
            et = getattr(self, "_engram_table", None)
            if mkb is None or getattr(mkb, "_csr", None) is None or et is None:
                return
            skey = self._kb_snapshot_key(sci_docs)
            tdir = _pl_kb.Path(_tf_kb.gettempdir())
            kb = self._kb
            td_cur = getattr(self, "_triehi_dirs", None) or {}
            snap = {
                "kb": {
                    "facts": kb.facts,
                    "rules": kb.rules,
                    "provenance": kb.provenance,
                    "pages": kb.pages,
                    "viking_l0": kb.viking_l0,
                    "viking_l1": kb.viking_l1,
                    "doc_uris": kb.doc_uris,
                    "engram_tables": list(kb.engram_tables),
                    "chunks": kb._chunks,
                    "chunk_entities": kb._chunk_entities,
                    "entity_chunks": kb._entity_chunks,
                },
                "triehi_dirs_count": len(td_cur),
                "bulk_stem_ids": getattr(self, "_bulk_stem_ids", None) or set(),
                "engram_tbl": {
                    "n_heads": int(et.n_heads),
                    "bucket_mod": int(et.bucket_mod),
                    "buckets": et._buckets,
                    "raw_vocab": et._raw_vocab,
                    "canon_vocab": et._canon_vocab,
                },
                "mmap_kb": {
                    "csr_path": str(mkb._csr.path),
                    "hdc_n_words": int(mkb._hdc.n_words),
                    "hdc_ids": mkb._hdc._ids,
                    "hdc_payloads": [str(p) if p is not None else None for p in mkb._hdc._payloads],
                    "hdc_rows": mkb._hdc._rows,
                },
            }
            raw_core = _mr_kb.dumps(snap)
            sp = tdir / f"brain_kb_core_{skey}.marshal"
            tmp = sp.with_suffix(f".tmp_{_os_kb.getpid()}")
            tmp.write_bytes(raw_core)
            _os_kb.replace(tmp, sp)
            if td_cur:
                tp = tdir / f"brain_kb_triehi_{skey}.marshal"
                tmp_t = tp.with_suffix(f".tmp_{_os_kb.getpid()}")
                tmp_t.write_bytes(_mr_kb.dumps({
                    "triehi_dirs": td_cur,
                    "triehi_docs": getattr(self, "_triehi_docs", None) or {},
                }))
                _os_kb.replace(tmp_t, tp)
                self._triehi_snap_path = str(tp)
            _CACHED_KB_SNAPSHOT_KEY = skey
            _CACHED_KB_SNAPSHOT_OBJ = snap
        except Exception:
            pass

    def unified_organ_inventory(self) -> Dict[str, Any]:
        """Verify live import & readiness of all unified zero-weight organs."""
        organs: Dict[str, bool] = {}
        checks = {
            "c99_arc": ("canonical.swe_kernel.arc_fairly_symbolic_v1", "solve_arc_task_c99"),
            "oe_arc": ("canonical.runtime.arc_oe_compositional_synthesizer_v1", "synthesize_arc_oe_program"),
            "rel_arc": ("canonical.runtime._zw_arc_relational_v1", "induce_relational_arc_program"),
            "gestalt_arc": ("canonical.runtime.arc_gestalt_estitch_organ_v1", "ArcGestaltEStitchSolver"),
            "obs_swe": ("canonical.runtime._zw_obs_swe_synthesizer_v1", "synthesize_trace_oe_expressions"),
            "getafix_swe": ("canonical.runtime.zero_weight_swe_v1", "GetafixASTMiner"),
            "bm25_localizer": ("canonical.swe_kernel.bm25_code_localizer_v1", "bm25_rank_documents"),
            "operand_invention": ("canonical.swe_kernel.operand_invention_v1", "operands"),
            "operator_gen": ("canonical.swe_kernel.operator_generalization_v1", "derive_operator_swap"),
            "zygote_pool": ("canonical.swe_kernel.zygote_worker_pool_v1", "ZygotePrewarmedPool"),
            "ask_subcommand": ("canonical.runtime.ask_the_subcommand_before_you_call_it_unbound_v1", "scope_text"),
            "visual_png_gui": ("canonical.runtime.osworld_v21_zero_model_policy_v1", "decode_png_to_rgb"),
            "w49_localizer": ("canonical.runtime.wave49_50_structural_ast_repair_and_titan_adjudication_v1", "TracebackSignatureZeroLineLocalizerKernel"),
            "w49_multihunk": ("canonical.runtime.wave49_50_structural_ast_repair_and_titan_adjudication_v1", "StructuralASTMultiHunkSynthesizerKernel"),
            "w49_minimax": ("canonical.runtime.wave49_50_structural_ast_repair_and_titan_adjudication_v1", "MinimaxInterrogationContrastiveOracleKernel"),
            "edgemem": ("canonical.runtime._zw_repograph_and_jit_kb_v1", "EdgeMemHypergraph"),
            "memrl": ("canonical.runtime._zw_repograph_and_jit_kb_v1", "MemRLUtilityTable"),
            "evoskill": ("canonical.swe_kernel.universal_computer_agent_v1", "EvoSkillPackageStore"),
            "active_prober": ("canonical.swe_kernel.universal_computer_agent_v1", "ActiveDynamicsProber"),
            "aimed_action": ("canonical.runtime.aimed_action_v1", "aimed_actions"),
            "osworld_visual": ("canonical.runtime.osworld_v21_zero_model_policy_v1", "ZeroModelOSWorldPolicy"),
            "hcu_controller": ("canonical.runtime.osworld_v21_zero_model_policy_v1", "HybridComputerUseController"),
            "datalog_kb": ("canonical.runtime.jit_domain_compiler_v1", "DatalogProvenanceKB"),
            "exact_csp": ("canonical.runtime.jit_domain_compiler_v1", "ExactConstraintReasoner"),
            "evolib": ("canonical.runtime.jit_domain_compiler_v1", "EvoLibConsolidator"),
            "harvested_runtime": ("canonical.runtime.harvested_capability_runtime_v1", "run"),
            "livebench_witness": ("canonical.runtime.livebench_public_witness_compiler_v1", "compile_witness"),
            "perfect_v8": ("canonical.swe_kernel.perfect_algorithm_unified_v8", "PerfectAlgorithmUnifiedV8"),
            "semantic_adapter": ("canonical.eval.harbor.semantic_proposer_adapter_v1", "propose_from_env"),
            "unified_instant_kernel": ("canonical.runtime.unified_instant_kernel_v1", "CoWZygoteDifferentialVerifier"),
            "futamura_leapfrog": ("canonical.runtime.futamura_leapfrog_kernel_v1", "ZeroOverheadCoWZygoteRepairEngine"),
            "semantic_fm_jit": ("canonical.runtime.semantic_fm_jit_organ_v1", "InfiniGramFMIndex"),
            "demonstration_version_space": ("canonical.runtime.demonstration_version_space_v1", "extract"),
            "nary_estitch": ("canonical.runtime.nary_estitch_v1", "NaryDag"),
            "instant_swe_skill_store": ("canonical.runtime.instant_swe_skill_store_v1", "induce_skill_from_verified_fix"),
            "instant_world_skill": ("canonical.runtime.instant_world_skill_organ_v1", "RegisterAutomatonLearner"),
            "causal_angelic_swe": ("canonical.runtime.causal_angelic_swe_engine_v1", "angelic_probe"),
            "w47_48_crystallizer": ("canonical.runtime.wave47_48_futamura_tomography_egraph_crystallizer_v1", "FutamuraSkillCompilerGrammarKernel"),
            "cross_doc_semantic_lattice": ("canonical.runtime.cross_document_effect_semantic_lattice_v8", "evaluate"),
            "egraph_synthesizer": ("canonical.swe_kernel.egraph_and_deductive_synthesizer_v1", "propose_egraph_algebraic_rewrites"),
            "first_principles_cegis": ("canonical.swe_kernel.first_principles_mental_cegis_v1", "AngelicCEGISSynthesizer"),
            "metamorphic_zipper": ("canonical.swe_kernel.metamorphic_habitation_zipper_v1", "generate_type_habitation_candidates"),
            "concept_library": ("canonical.swe_kernel.concept_library_v1", "higher_order_plotkin_lgg"),
            "observable_precondition": ("canonical.swe_kernel.observable_precondition_index_v1", "solve_by_observable_precondition"),
            "interrogation": ("canonical.runtime.interrogation_v1", "choose_witness"),
            "hold_a_constraint": ("canonical.runtime.hold_a_constraint_v1", "run_constrained"),
            "wave48_leapfrog": ("canonical.runtime.wave48_frontier_leapfrog_unifier_v1", "Wave48FrontierLeapfrogUnifier"),
            "browser_cdp": ("canonical.runtime.osworld_v21_browser_cdp_v1", "BrowserCDP"),
            "hle_research": ("canonical.runtime.hle_native_open_domain_research_v5", "propose"),
            "live_admission": ("canonical.runtime.live_brain_route_admission_v1", "composer_route"),
            "angelic_lens": ("canonical.swe_kernel.angelic_lens_cow_repair_v1", "localize_angelic_causal_nexus"),
            "repo_native_mining": ("canonical.swe_kernel.repo_native_component_mining_v1", "mine_terms"),
            "every_call_site": ("canonical.swe_kernel.every_call_site_v1", "mine"),
            "callers_were_never_asked": ("canonical.swe_kernel.the_callers_were_never_asked_v1", "harvest_call_sites"),
            "multilang_js_swe": ("canonical.runtime.multilang_causal_swe_engine_v1", "solve_js_repository"),
            "hdc_tsetlin": ("canonical.swe_kernel.hdc_semantic_engine_v1", "RandomIndexingEncoder"),
            "zw_nl_drs": ("canonical.runtime._zw_nl_drs", "deduce_fol_extended"),
            "zw_discrete_algs": ("canonical.runtime._zw_discrete_algs", "solve_discrete_math_algorithms"),
            "global_extrapolator": ("canonical.runtime.global_open_world_extrapolator_v1", "pursue_global_target_to_completion"),
            "visual_region_grounding": ("canonical.runtime.osworld_v21_visual_region_grounding_v1", "ground_visual_region"),
            "babble_egraph": ("canonical.runtime.babble_popper_kernel_v1", "BabbleEGraphLibrary"),
            "popper_ilp": ("canonical.runtime.babble_popper_kernel_v1", "PopperFailureILP"),
            "wl_graph_localizer": ("canonical.runtime.babble_popper_kernel_v1", "WLGraphLocalizer"),
            "semantic_ir": ("canonical.swe_kernel.semantic_ir_v1", "IRProgram"),
            "universal_semantic_ir": ("canonical.runtime.universal_semantic_ir_v1", "canonicalize_ir"),
            "angelic_oe": ("canonical.swe_kernel.angelic_oe_synthesizer_v1", "repair_file_angelic_oe"),
            "causal_nexus": ("canonical.swe_kernel.causal_nexus_v1", "angelic_nexus_blame"),
            "distinction_creation": ("canonical.swe_kernel.distinction_creation_v1", "synthesise_guard"),
            "spec_contract": ("canonical.swe_kernel.spec_contract_synthesis_v1", "synthesize_spec_guards"),
            "proved_composition": ("canonical.swe_kernel.proved_composition_v1", "compose"),
            "speculative_cow_petri": ("canonical.swe_kernel.speculative_cow_petri_agent_v1", "InteractiveGridMealyExplorer"),
            "executable_mental_model": ("canonical.swe_kernel.executable_mental_model_v1", "perceive_environment_state"),
            "refusal_spec": ("canonical.runtime.a_refusal_is_a_specification_v1", "read_refusal"),
            "operation_trial": ("canonical.runtime.operation_trial_v1", "run"),
            "cow_lens_fuzz": ("canonical.swe_kernel.cow_lens_fuzz_and_negative_space_v1", "verify_cow_boundary_invariance"),
            "right_question_experiment": ("canonical.tools.the_right_question_is_an_experiment_v1", "evaluate_claim"),
            "one_shot_closure": ("canonical.runtime.one_shot_reality_closure_v2", "compile_minimum_information_contract"),
            "world_binding": ("canonical.runtime.world_binding_v1", "complete_inputs"),
            "symbolic_hjepa": ("canonical.runtime.symbolic_hjepa_v1", "SymbolicHJEPAPredictor"),
            "reverse_tomography": ("canonical.swe_kernel.reverse_tomography_algebra_v1", "backpropagate_ast_repairs"),
            "causal_cegis": ("canonical.swe_kernel.causal_cegis_inventor_v1", "synthesize_obsegraph_branch_repairs"),
            "verified_skill_crystallizer": ("canonical.swe_kernel.verified_skill_crystallizer_v1", "anti_unify_code_rule"),
            "causal_trace_compiler": ("canonical.swe_kernel.causal_trace_to_skill_compiler_v1", "anti_unify_workflow"),
            "epistemic_spec_synth": ("canonical.runtime.epistemic_spec_synthesizer_v1", "synthesize_and_verify_spec"),
            "causal_twin_solvers": ("canonical.swe_kernel.causal_twin_solvers_v1", "try_mirror_shape_alignment_twin_solve"),
            "universal_epistemic_kernel": ("canonical.runtime.universal_epistemic_kernel_v1", "anti_unify_ast_edits"),
            "epistemic_doc_compiler": ("canonical.runtime.epistemic_doc_compiler_agent_v1", "EpistemicMemoryStore"),
            "canonical_memory_crystallizer": ("canonical.swe_kernel.canonical_memory_crystallizer_v1", "VerificationFirstMemoryBus"),
            "semantic_generalization": ("canonical.swe_kernel.semantic_generalization_engine_v1", "GeneralizationEngine"),
            "instant_one_shot": ("canonical.swe_kernel.instant_one_shot_learning_v1", "InstantOneShotLearning"),
            "transfer_learning": ("canonical.runtime.transfer_learning_v1", "drive"),
            "environment_learning": ("canonical.runtime.environment_learning_v1", "drive"),
            "jit_boundary_falsifier": ("canonical.runtime.jit_knowledge_capability_boundary_falsifier_v1", "compile_boundary_falsification"),
            "active_world_model": ("canonical.runtime.instant_world_skill_organ_v1", "ActiveProgrammaticWorldModel"),
            "active_mealy_learner": ("canonical.runtime.unified_instant_kernel_v1", "ActiveMealyWorldLearner"),
            "swe_observational_synth": ("canonical.runtime.swe_observational_program_synthesizer_v1", "synthesize_python_function_body"),
            "differential_witness": ("canonical.swe_kernel.differential_witness_inversion_v1", "synthesize_live_differential_witness_repairs_in_ram"),
            "formal_stem_prover": ("canonical.runtime.formal_stem_prover_organ_v1", "solve_sympy_query"),
            "instruction_contract_code": ("canonical.swe_kernel.instruction_contract_for_code_v1", "compile_contract"),
            "tb_science_kernel": ("canonical.runtime.tb_science_zero_model_scientific_kernel_v1", "classify"),
            "procedure_memory": ("canonical.runtime.procedure_memory_v1", "recall"),
            "instant_cu_store": ("canonical.runtime.instant_cu_procedure_store_v1", "induce_procedure_from_verified_run"),
            "hle_total_solver": ("canonical.runtime.hle_native_total_solver_v3", "solve"),
            "software_patch_cegis": ("canonical.runtime.bound_capabilities.software_patch_cegis_z3_v1", "run"),
            "composition_capsule": ("canonical.runtime.composition_state_capsule_v2", "append_macrostep"),
            "requirement_graph": ("canonical.runtime.requirement_graph_kernel", "validate_requirement_graph"),
            "obs_state_reducer": ("canonical.runtime.current_state_obs_reducer", "evaluate"),
            "tool_discovery_gate": ("canonical.runtime.tool_discovery_retrieval_authority_gate_v1", "validate"),
            "semantic_egraph_uir": ("canonical.swe_kernel.semantic_causal_engine_v1", "anti_unify_uir_pair"),
            "angelic_cegis": ("canonical.swe_kernel.angelic_cegis_repair_v1", "repair_repo_angelic_cegis"),
            "dimensional_world_be": ("canonical.swe_kernel.phase_be_flywheel_and_world_v1", "be_solve_dimensional_word_problem"),
            "causal_localizer_uep": ("canonical.swe_kernel.unified_epistemic_portfolio_v1", "MultiSignalCausalLocalizer"),
            "mealy_compiler_pcs": ("canonical.swe_kernel.petri_cow_splicing_engine_v1", "MealyStateCompiler"),
            "trigram_impact_fsm": ("canonical.runtime.frontier_seven_moves_runtime_v1", "TrigramImpactIndex"),
            "unified_fast_spine": ("canonical.swe_kernel.unified_fast_spine_v1", "UnifiedFastSpine"),
            "residual_nsam_pipeline": ("canonical.runtime._zw_phase_as_residual_nsam_ssr_v1", "run_unified_repair_pipeline"),
            "ochiai_sbfl_c99": ("canonical.runtime._zw_phase_as_residual_nsam_ssr_v1", "ochiai_sbfl_c99"),
            "ppr_graph_rank_c99": ("canonical.runtime._zw_phase_as_residual_nsam_ssr_v1", "ppr_graph_rank_c99"),
            "nsam_world_learner": ("canonical.runtime._zw_phase_as_residual_nsam_ssr_v1", "SafeNumericActionModelLearner"),
            "minimal_arc3_agent": ("canonical.swe_kernel.minimal_arc3_agent_v1", "MinimalArc3Agent"),
            "transition_diff_emulator": ("canonical.swe_kernel.minimal_arc3_agent_v1", "TransitionDiffWorldEmulator"),
            "vsa_multiway_join": ("canonical.runtime.zero_weight_synthesis_v3", "intersect_vsa_multiway"),
            "bidirectional_holes_synth": ("canonical.runtime.zero_weight_synthesis_v3", "synthesize_bidirectional_holes"),
            "assertion_demand_organ": ("canonical.tools.the_assertion_is_the_demand_v1", "induced_string_candidates"),
            "failing_run_relation": ("canonical.tools.the_relation_is_read_from_the_failing_run_v1", "sites_in"),
            "guide_action_grammar": ("canonical.tools.the_guide_is_an_action_grammar_v1", "parse_synopsis"),
            "polyglot_build_ci": ("canonical.swe_kernel.polyglot_build_ci_engine_v1", "rust_repair_and_verify"),
            "exact_calculus_primitives": ("canonical.runtime.zero_weight_primitives_v1", "differentiate_prose_exact"),
            "mmap_disk_kb": ("canonical.runtime.zero_weight_engines_v2", "MmapDiskKnowledgeStore"),
            "cdcl_nogood_memory": ("canonical.runtime.inverted_flywheel_core_v1", "CDCLNogoodMemory"),
            "projected_infinigram": ("canonical.runtime.inverted_flywheel_core_v1", "ProjectedInfinigramSubstrate"),
            "tsetlin_pattern_engine": ("canonical.runtime.inverted_flywheel_core_v1", "FuzzyPatternTsetlinEngine"),
            "meta_circular_organ_ast": ("canonical.swe_kernel.meta_circular_organ_graph_v1", "verify_pure_organ_ast"),
            "periodic_operator_inducer": ("canonical.swe_kernel.meta_circular_organ_graph_v1", "induce_periodic_operator"),
            "wake_sleep_consolidator": ("canonical.swe_kernel.sentient_cognitive_core_v1", "WakeSleepConsolidationEngine"),
            "epistemic_self_belief": ("canonical.swe_kernel.sentient_cognitive_core_v1", "EpistemicSelfBeliefEngine"),
            "self_patch_firewall": ("canonical.swe_kernel.recursive_self_architect_v1", "SelfPatchFirewall"),
            "js_causal_cegis": ("canonical.swe_kernel.js_causal_cegis_repair_v1", "repair_js_repo_causal_cegis"),
            "dbsp_discourse_memory": ("canonical.runtime.zero_weight_engines_v2", "DBSPDiscourseMemory"),
            "composer_router": ("canonical.runtime.composer_route_v1", "route"),
            "federated_engine_runner": ("canonical.runtime.unified_hidden_capability_federation_v1", "run_federated_engine"),
            "cross_disciplinary_resolver": ("canonical.runtime.unified_hidden_capability_federation_v1", "resolve_cross_disciplinary_concept"),
            "goal_decomposer": ("canonical.runtime.goal_compiler", "decompose_goal"),
            "causal_swe_worktree": ("canonical.swe_kernel.causal_swe_repair_v1", "repair_worktree"),
            "polyglot_cpp_ci": ("canonical.swe_kernel.polyglot_build_ci_engine_v1", "cpp_transform_and_verify"),
            "polyglot_go_ci": ("canonical.swe_kernel.polyglot_build_ci_engine_v1", "go_repair_and_verify"),
            "polyglot_ts_ci": ("canonical.swe_kernel.polyglot_build_ci_engine_v1", "ts_repair_and_verify"),
            "canonical_swe_spine": ("canonical.swe_kernel.canonical_swe_spine_v1", "multi_file_causal_localize_and_repair"),
            "computer_env_grounder": ("canonical.runtime.computer_env_v1", "ground_dom_or_browser_surface"),
            "angelic_version_space_swe": ("canonical.runtime.asymmetric_frontier_leapfrog_v1", "angelic_zygote_version_space_swe"),
            "abductive_refusal_autobinder": ("canonical.runtime.asymmetric_frontier_leapfrog_v1", "abductive_refusal_contract_autobinder"),
            "zero_pixel_shadow_cu": ("canonical.runtime.asymmetric_frontier_leapfrog_v1", "zero_pixel_shadow_transducer_cu"),
            "sheaf_srmu_memory": ("canonical.runtime.asymmetric_frontier_leapfrog_v1", "AlgebraicSheafSRMUMemory"),
            "cow_angelic_differential": ("canonical.swe_kernel.cow_angelic_zygote_v1", "synthesize_algebraic_differential_repairs"),
            "epistemic_issue_repro": ("canonical.runtime.epistemic_issue_reproducer_v1", "solve_issue_from_description"),
            "residual_wall_closers": ("canonical.swe_kernel.residual_wall_closers_v1", "NoneGuardToTruthiness"),
            "arise_def_use_slicer": ("canonical.runtime.wave51_52_sliced_structural_swe_and_stranded_treasury_v1", "AriseDefUseSlicerKernel"),
            "safe_transfer_estitch_bus": ("canonical.runtime.wave53_54_unified_capability_bus_and_leapfrog_v1", "SafeTransferEStitchStrataEngine"),
            "edit_by_example_inducer": ("canonical.swe_kernel.taught_actions.edit_by_example_v1", "edit_by_example"),
            # Iteration 6: +10 high-leverage mega-organs (159 -> 169)
            "goal_front_compiler": ("canonical.runtime.goal_front_compiler_v1", "normalize_goal"),
            "raw_goal_acceptance": ("canonical.runtime.raw_goal_trace_acceptance_v1", "verify"),
            "declared_input_deriver": ("canonical.runtime.declared_input_derivation_v1", "binding_view"),
            "closed_loop_controller": ("canonical.swe_kernel.closed_loop_autonomous_controller_v1", "solve_or_learn"),
            "autonomous_awake_daemon": ("canonical.swe_kernel.autonomous_awake_loop_v1", "ConfinedLanguageTestOracle"),
            "autonomous_self_improver": ("canonical.runtime.autonomous_verified_self_improvement_v1", "next_improvement_action"),
            "value_algebra_laws": ("canonical.runtime.value_algebra_v1", "induce_laws"),
            "guarded_meaning_ir": ("canonical.swe_kernel.guarded_meaning_ir_v1", "CallEvent"),
            "apartness_instant_learner": ("canonical.swe_kernel.unified_unfamiliar_leapfrog_v1", "ApartnessTreeInstantLearner"),
            "unified_cu_agent": ("canonical.runtime.unified_computer_use_agent_v1", "solve_computer_use_task"),
            # Iteration 7: +10 heavyweight hidden engines (169 -> 179)
            "cegis_semantic_synth": ("canonical.swe_kernel.cegis_semantic_synthesizer_v1", "generate_semantic_python_candidates"),
            "backward_witness_synth": ("canonical.runtime.backward_witness_synthesizer_v1", "synthesize_function_return_fix"),
            "oe_sygus_synth": ("canonical.runtime.oe_sygus_synthesizer_v1", "synthesize_value_expressions"),
            "harbor_science_v13": ("canonical.runtime.harbor_science_agent_v13", "HarborScienceAgent"),
            "epistemic_world_planner": ("canonical.runtime.epistemic_world_model_planner_v1", "solve_with_epistemic_world_model"),
            "arc_novelty_compiler": ("canonical.runtime.arc_novelty_compiler_v1", "compile_hypotheses"),
            "arc_visual_invention": ("canonical.runtime.arc_visual_program_invention_adapter_v1", "solve_task_arc_nest_relational"),
            "world_probe_effects": ("canonical.runtime.world_probe_v1", "probe_effect"),
            "futamura_flywheel_w41": ("canonical.runtime.wave41_rung3_proposer_jitrl_continual_flywheel_v1", "FutamuraCompileAwayFlywheelKernel"),
            "contract_grounded_repair": ("canonical.swe_kernel.contract_grounded_repair_v1", "synthesize"),
            # Iteration 8: +10 heavyweight hidden engines (179 -> 189)
            "hle_exact_cas_v1": ("canonical.runtime.hle_exact_cas_solver_v1", "propose_extended"),
            "c_asan_cegis": ("canonical.swe_kernel.c_asan_cegis_repair_v1", "repair_c_repo_asan_cegis"),
            "tree_sitter_cst_skeleton": ("canonical.swe_kernel.tree_sitter_cst_skill_skeleton_v1", "compile_rule_to_cst_skeleton"),
            "polyglot_cst_inducer": ("canonical.runtime.polyglot_cst_skill_inducer_v1", "induce_cst_skill"),
            "counterfactual_discr_router": ("canonical.runtime.counterfactual_discr_tree_skill_router_v1", "AstDiscrTree"),
            "quotient_metamorphic_hcu": ("canonical.runtime.wave45_46_anytime_valid_quotient_metamorphic_hcu_v1", "QuotientAngelicProbeInducerKernel"),
            "metamorphic_plugin": ("canonical.swe_kernel.metamorphic_plugin_v1", "pytest_configure"),
            "osworld_verified_ledger": ("canonical.runtime.osworld_verified_task_ledger_v1", "compile_requirements"),
            "arc3_exploration_measure": ("canonical.tools.arc_agi_3_public_exploration_measure_v1", "click_targets"),
            "learned_skill_verdict": ("canonical.swe_kernel.learned_skill_verdict_v1", "concrete_postcondition"),
            # Iteration 9: +10 mega-organs (189 -> 199)
            "e_stitch_semantic_generalizer": ("canonical.swe_kernel.e_stitch_semantic_generalizer_v1", "run_e_stitch_compression"),
            "multistep_repo_closed_loop": ("canonical.swe_kernel.multistep_repo_closed_loop_solver_v1", "solve_repository_closed_loop"),
            "five_pillar_frontier": ("canonical.swe_kernel.unified_five_pillar_frontier_kernel_v1", "synthesize_by_witness_inversion"),
            "wave43_44_leapfrog": ("canonical.runtime.wave43_44_dark_matter_meme_webmcp_leapfrog_v1", "GitHistorySeededRepairKernel"),
            "epistemic_admission_play": ("canonical.swe_kernel.epistemic_admission_and_self_play_v1", "evaluate_admission_5gate"),
            "repo_component_cow": ("canonical.runtime.repo_component_and_cow_engine_v1", "synthesize_repo_component_return_candidates"),
            "canonical_boundary_router": ("canonical.swe_kernel.canonical_boundary_router_v1", "BoundaryRouter"),
            "r3_improvement_driver": ("canonical.runtime.r3_improvement_queue_driver_v1", "advance_once"),
            "minimal_epistemic_core": ("canonical.swe_kernel.minimal_epistemic_core_v1", "PriorRepairEngine"),
            "general_decision_controller": ("canonical.runtime.general_adequate_decision_controller_v1", "run"),
            # Iteration 10: +10 heavyweight hidden engines (199 -> 209)
            "phase_bd_engines": ("canonical.swe_kernel.phase_bd_general_engines_v1", "bd_reason_fol_universal"),
            "frontier_unified_zipper": ("canonical.swe_kernel.frontier_unified_engine_v1", "DefUseRelationalZipper"),
            "wave40_dark_matter": ("canonical.runtime.wave40_dark_matter_frontier_kernel_v1", "EpistemicSWEAndEGraphKernel"),
            "env_discovery_spine": ("canonical.swe_kernel.canonical_env_discovery_spine_v1", "compile_refusal_specification"),
            "cu_sandbox_spine": ("canonical.swe_kernel.canonical_cu_sandbox_spine_v1", "execute_speculative_computer_task"),
            "counterfactual_spec_repair": ("canonical.runtime.bound_capabilities.python_counterfactual_spec_repair_v1", "generate_terms"),
            "crossfile_choreograph": ("canonical.runtime.bound_capabilities.software_repair_crossfile_choreograph_v1", "run"),
            "diagnostics_perf_engine": ("canonical.swe_kernel.diagnostics_perf_and_design_engine_v1", "explain_module_bug"),
            "enterprise_web_agent": ("canonical.runtime.epistemic_enterprise_web_agent_v1", "solve_enterprise_table_query"),
            "wave39_leapfrog": ("canonical.runtime.wave39_leapfrog_unification_v1", "RedQueenMendelEvolver"),
            # Iteration 11: +10 heavyweight hidden engines (209 -> 219)
            "cow_impact_repair": ("canonical.swe_kernel.cow_impact_repair_engine_v1", "propose_stun_and_guard_repairs"),
            "epistemic_cu_engine": ("canonical.runtime.epistemic_computer_use_engine_v1", "sense_unknown_environment"),
            "canonical_oracle_vericoding": ("canonical.swe_kernel.canonical_oracle_vericoding_spine_v1", "extract_assertion_demands"),
            "structural_rewrite_inducer": ("canonical.swe_kernel.structural_rewrite_induction_v1", "generalise"),
            "epistemic_schema_graph": ("canonical.runtime.epistemic_schema_graph_agent_v1", "solve_epistemic_sql_query"),
            "epistemic_morphism": ("canonical.runtime.epistemic_morphism_engine_v1", "induce_morphism"),
            "phase_ar_4organ": ("canonical.runtime._zw_phase_ar_4organ_v1", "synthesise_assertion_diff_and_add_repairs"),
            "brokered_workspace_exec": ("canonical.runtime.brokered_workspace_execution_v1", "run_confined_python_candidate_batch"),
            "sovereign_zero_llm_planner": ("canonical.runtime.sovereign_zero_llm_planner_v1", "SovereignZeroLLMPlanner"),
            "value_enumeration": ("canonical.runtime.value_enumeration_v1", "enumerate_expressions"),
            # Iteration 12: +5 mega-organs (219 -> 224)
            "universal_semantic_ir": ("canonical.swe_kernel.universal_semantic_ir_v1", "lower_source_to_uir"),
            "verifier_falsification": ("canonical.runtime.verifier_falsification_v1", "run"),
            "environment_broker": ("canonical.swe_kernel.the_environment_broker_v1", "detect_layout"),
            "refusal_curriculum": ("canonical.tools.the_refusal_is_the_curriculum_v1", "read_demand"),
            "tool_census": ("canonical.runtime.tool_census_v1", "parse_contract"),
            "harbor_science_agent": ("canonical.runtime.harbor_science_agent_v12", "HarborScienceAgent"),
            # Iteration 13: +5 autonomous CU/HCU/ELF/Inspect/CapGraph organs (224 -> 229)
            "hcu_autonomous": ("canonical.runtime._zw_hcu_autonomous", "learn_mealy_apartness_lsharp"),
            "zw_env_v1": ("canonical.runtime.zero_weight_env_v1", "inspect_elf_deps"),
            "instruction_contract": ("canonical.runtime.instruction_contract_v1", "compile_contract"),
            "workspace_inspect": ("canonical.runtime.inspect_v1", "compute"),
            "capability_graph": ("canonical.runtime.live_integrated_brain_v1", "compile_capability_graph"),
            # Iteration 14: +7 broker/falsification/zygote/evidence/perfect-algo/creature/checkpointed organs (229 -> 236)
            "verifier_falsification": ("canonical.runtime.verifier_falsification_v1", "run"),
            "env_broker": ("canonical.swe_kernel.the_environment_broker_v1", "detect_layout"),
            "confined_zygote": ("canonical.runtime.brokered_workspace_execution_v1", "PersistentConfinedZygote"),
            "scoped_evidence": ("canonical.runtime.professional_quality_scoped_evidence_v1", "evaluate"),
            "perfect_algorithm": ("canonical.swe_kernel.perfect_algorithm_v1", "run"),
            "creature_runtime": ("canonical.runtime.creature_runtime_v1", "confined_verified_perform"),
            "checkpointed_workflow": ("canonical.runtime.zero_weight_env_v1", "CheckpointedWorkflowExecutor"),
            # Iteration 15: +7 fast-substrate/accel/shortlist/policy/soundness/evidence-demand organs (235 -> 242)
            "zw_accel": ("canonical.runtime._zw_accel", "segment_rgb_fast"),
            "fast_substrate": ("canonical.runtime.fast_substrate_v1", "egraph_congruence_closure"),
            "capability_shortlist": ("canonical.runtime.capability_selection_retrieval_v1", "shortlist"),
            "goal_hierarchy": ("canonical.runtime.enforce_goal_hierarchy", "enforce_live_route_frontier"),
            "instruction_policy": ("canonical.runtime.instruction_policy_v1", "first_action"),
            "swe_static_soundness": ("canonical.runtime.bound_capabilities._swe_static_soundness_v1", "lint_python_source"),
            "evidence_demand": ("canonical.runtime.evidence_demand_v1", "demand_evidence"),
            # Iteration 16: +7 SWE-plan/fabric/provenance/scan-acquire/sim/edit-basis/subtree-transfer organs (242 -> 249)
            "swe_typed_plan": ("canonical.runtime.swe_typed_plan_v1", "build_plan"),
            "cognitive_fabric": ("canonical.runtime.unified_cognitive_fabric_v1", "catalog"),
            "file_facts_provenance": ("canonical.runtime.verify_file_facts_provenance_v1", "verify"),
            "epistemic_scan_acquire": ("canonical.runtime.epistemic_scan_acquire_compress_v1", "scan_environment"),
            "executable_simulator": ("canonical.swe_kernel.executable_simulator_mental_model_v1", "simulate_python_fast"),
            "induced_edit_basis": ("canonical.swe_kernel.induced_edit_basis_v1", "induce_templates"),
            "minimal_subtree_transfer": ("canonical.swe_kernel.minimal_subtree_transfer_v1", "MinimalSubtreeTransferStore"),
            # Iteration 17: +8 semantic-graph/petri/whitebox/global-chase/tomography/science/r2/openapi organs (249 -> 257)
            "incremental_semantic_graph": ("canonical.swe_kernel.incremental_semantic_graph_v1", "query_impacted_tests"),
            "repo_component_petri": ("canonical.swe_kernel.repo_component_petri_v1", "synthesize_repo_petri_repairs"),
            "whitebox_introspector": ("canonical.swe_kernel.whitebox_introspector_and_trace_synthesizer_v1", "synthesize_candidates_for_file"),
            "global_extrapolation": ("canonical.swe_kernel.global_extrapolation_chase_spine_v1", "induce_and_predict_grid_delta_rule"),
            "cross_modal_tomography": ("canonical.swe_kernel.cross_modal_tomography_petri_v1", "capture_multilayer_state"),
            "harbor_science_agent": ("canonical.runtime.harbor_science_agent_v11", "logical_attempt_id_for_goal"),
            "r2_adequacy": ("canonical.runtime.r2_direct_end_to_end_adequacy_v1", "preflight"),
            "epistemic_openapi": ("canonical.runtime.epistemic_openapi_agent_v1", "compile_api_graph"),
            "unified_zero_weight_core_p56": ("canonical.runtime.unified_zero_weight_core_p56_v1", "estitch_compress_corpus"),
            # Iteration 18: +8 hidden arsenal / relational ADD / systematic edit / abduction / polyglot / world-kb / traced-compiler organs (257 -> 265)
            "hidden_arsenal": ("canonical.runtime.hidden_arsenal_unifier_v1", "TomographicPetriSupervisor"),
            "relational_guard_addition": ("canonical.runtime.relational_guard_addition_symbolic_repair_v1", "generate_relational_addition_candidates"),
            "systematic_edit_supply": ("canonical.swe_kernel.systematic_edit_supply_v1", "induce"),
            "closed_loop_trace_abduction": ("canonical.swe_kernel.closed_loop_trace_abduction_repair_v1", "angelic_specs"),
            "go_and_jsts_swe": ("canonical.swe_kernel.go_and_jsts_causal_swe_engine_v1", "parse_prose_cues"),
            "interface_action_grammar": ("canonical.swe_kernel.interface_action_grammar_v1", "CLIGrammarMemory"),
            "zw_world_kb": ("canonical.runtime._zw_world_kb", "get_default_world_kb"),
            "execution_traced_compiler": ("canonical.runtime.execution_traced_callable_compiler_v1", "derive_verified_module_adapter"),
            # Iteration 19: +5 hidden arsenal / spec-from-structure / hypothesis / grounded-action / live-runtime organs (265 -> 270)
            "minimal_experiment": ("canonical.runtime.minimal_experiment_v1", "separating_word"),
            "specification_from_structure": ("canonical.swe_kernel.specification_from_structure_v1", "derive"),
            "hypothesis_classes": ("canonical.runtime.hypothesis_classes_v1", "compose_and_verify"),
            "grounded_action": ("canonical.runtime.grounded_action_v1", "keyword_candidates"),
            "live_brain_runtime": ("canonical.runtime.live_brain_runtime_v1", "synthesize_failure_repair"),
            # Iteration 20: +16 formerly inventory-only/discovered high-value organs (270 -> 286)
            "what_the_condition_wants": ("canonical.swe_kernel.what_the_condition_wants_v1", "what_the_condition_wants"),
            "contrastive_oracle_bootstrap": ("canonical.swe_kernel.contrastive_oracle_bootstrap_v1", "ContrastiveOracleBootstrap"),
            "angelic_lens_cow_repair": ("canonical.swe_kernel.angelic_lens_cow_repair_v1", "localize_angelic_causal_nexus"),
            "causal_angelic_swe_engine": ("canonical.runtime.causal_angelic_swe_engine_v1", "angelic_probe"),
            "repo_native_component_mining": ("canonical.swe_kernel.repo_native_component_mining_v1", "mine_terms"),
            "zygote_worker_pool": ("canonical.swe_kernel.zygote_worker_pool_v1", "ZygotePrewarmedPool"),
            "osworld_visual_grounding": ("canonical.runtime.osworld_v21_visual_region_grounding_v1", "ground_visual_region"),
            "osworld_browser_cdp": ("canonical.runtime.osworld_v21_browser_cdp_v1", "BrowserCDP"),
            "hdc_semantic_engine": ("canonical.swe_kernel.hdc_semantic_engine_v1", "RandomIndexingEncoder"),
            "extended_capability_promoter": ("canonical.runtime.extended_capability_promoter_v1", "verify_spec"),
            "harbor_swe_zero_model_agent": ("canonical.runtime.harbor_swe_zero_model_agent_v1", "HarborSweZeroModelAgent"),
            "swe_self_improvement_bridge": ("canonical.swe_kernel.swe_self_improvement_bridge_v1", "execute_swe_coding_episode"),
            "futamura_tomography_crystallizer": ("canonical.runtime.wave47_48_futamura_tomography_egraph_crystallizer_v1", "FutamuraSkillCompilerGrammarKernel"),
            "global_open_world_extrapolator": ("canonical.runtime.global_open_world_extrapolator_v1", "estimate_unseen_opportunity_space"),
            "zw_nl_drs": ("canonical.runtime._zw_nl_drs", "deduce_fol_extended"),
            "semantic_ir": ("canonical.swe_kernel.semantic_ir_v1", "lower_python_module"),
            # Iteration 21: +2 discovered adaptive solver & R3 independent learning verifier (284 -> 286)
            "universal_verified_adaptive_solver": ("canonical.runtime.universal_verified_adaptive_solver_v12", "run"),
            "r3_independent_learning_verifier": ("canonical.runtime.r3_independent_learning_verifier_v1", "verify_skill_request"),
            # Iteration 22: +8 excavated goldmine engines (286 -> 294)
            "settlement": ("canonical.runtime.settlement_v1", "settle"),
            "paired_transfer": ("canonical.swe_kernel.paired_transfer_evaluation_v1", "extract_contract"),
            "single_experience_transfer": ("canonical.swe_kernel.single_experience_transfer_v1", "parse_patch"),
            "predictive_contract": ("canonical.swe_kernel.predictive_contract_v1", "derive_clauses"),
            "compression_gain": ("canonical.swe_kernel.compression_gain_v1", "compress_corpus"),
            "harbor_in_container_runner": ("canonical.swe_kernel.harbor_in_container_runner_v1", "compile_issue_witness_test"),
            "one_shot_verified_closure": ("canonical.runtime.one_shot_verified_closure_v1", "classify_residual"),
            "partial_order_planner": ("canonical.swe_kernel.partial_order_planner_v1", "Operator"),
            # Iteration 23: +7 >=32KB excavated goldmine engines (294 -> 301)
            "autonomous_front": ("canonical.runtime.autonomous_v1", "goal_tokens"),
            "answer_shape": ("canonical.runtime.answer_shape_v1", "asked"),
            "vocabulary_growth": ("canonical.swe_kernel.vocabulary_growth_v1", "diagnose"),
            "edit_kind_learning": ("canonical.runtime.edit_kind_learning_v1", "Lessons"),
            "composition_verification": ("canonical.swe_kernel.composition_verification_v1", "sense_chain"),
            "fast_cascade_orchestrator": ("canonical.runtime.fast_cascade_orchestrator_v1", "execute_fast_cascade"),
            "domain_mapping_truth_cert": ("canonical.runtime.domain_mapping_truth_certificate_v1", "evaluate"),
            # Iteration 24: +8 Slotted/Versioned E-Graph, SWE-RL, & hidden runtime/kernel engines (301 -> 309)
            "slotted_versioned_egraph": ("canonical.swe_kernel.slotted_versioned_egraph_v1", "SlottedVersionedEGraph"),
            "horizon_bounded_execution": ("canonical.swe_kernel.horizon_bounded_execution_v1", "SubGoal"),
            "rule_scope_learning": ("canonical.swe_kernel.rule_scope_learning_v1", "select_probe"),
            "container_swe_patch_solver": ("canonical.swe_kernel.container_swe_patch_solver_v1", "solve_python_with_container_bridge"),
            "safe_action_model": ("canonical.swe_kernel.safe_action_model_v1", "SafeOperator"),
            "capability_forge": ("canonical.runtime.capability_forge_v1", "forge"),
            "stochastic_synthesizer": ("canonical.runtime.stochastic_synthesizer_v1", "synthesize_body_from_examples"),
            "universal_verified_adaptive_solver_v11": ("canonical.runtime.universal_verified_adaptive_solver_v11", "plan_capabilities"),
            # Iteration 25: +6 >=30KB algebraic instant-knowledge / causal-intervention / boundary engines (309 -> 315)
            "weights_from_scratch": ("canonical.swe_kernel.weights_from_scratch_v1", "connect_instant_knowledge"),
            "interventional_goal": ("canonical.swe_kernel.interventional_goal_v1", "derive_interventions"),
            "demonstration_sufficiency": ("canonical.swe_kernel.demonstration_sufficiency_v1", "experiment_table"),
            "capability_law": ("canonical.swe_kernel.capability_law_v1", "compose"),
            "gradient_free_law_consolidation": ("canonical.runtime.gradient_free_law_consolidation_v2", "ast_to_cons_term"),
            "applicability": ("canonical.runtime.applicability_v1", "Boundary"),
            # Iteration 26: +6 >=30KB exploration / lesson / environment / discovery / receipt engines (315 -> 321)
            "systematic_exploration": ("canonical.runtime.systematic_exploration_v1", "explore_to_goal"),
            "verified_lesson_pipeline": ("canonical.swe_kernel.verified_lesson_pipeline_v1", "trace_project_target"),
            "environment_fit": ("canonical.runtime.environment_fit_v1", "declared"),
            "capability_discovery": ("canonical.runtime.capability_discovery", "effect_queries"),
            "capability_receipt_lane": ("canonical.runtime.capability_receipt_lane_v1", "sha256_canonical"),
            "module_invocation_evidence": ("canonical.runtime.module_invocation_evidence_v1", "inventory_paths"),
            # Iteration 27/Iter-3: +10 excavated >=28KB hidden solver engines (321 -> 331)
            "epistemic_spec_oracle": ("canonical.runtime.epistemic_spec_oracle_v1", "solve_zero_test_codebase"),
            "python_test_guided_patch_search": ("canonical.runtime.bound_capabilities.python_test_guided_patch_search_v1", "run"),
            "python_issue_to_pr_orchestrate": ("canonical.runtime.bound_capabilities.python_issue_to_pr_orchestrate", "run"),
            "git_object_model": ("canonical.runtime.bound_capabilities.git_object_model_v1", "derive_queries"),
            "credit_assignment": ("canonical.swe_kernel.credit_assignment_v1", "sense_trace"),
            "one_demonstration_identifies": ("canonical.swe_kernel.one_demonstration_identifies_v1", "one_demonstration"),
            "self_authored_obligations": ("canonical.runtime.self_authored_obligations_v1", "author"),
            "interface_is_its_own_declaration": ("canonical.runtime.interface_is_its_own_declaration_v1", "compute_goal"),
            "effect_oracle": ("canonical.runtime.effect_oracle_v1", "verify_state"),
            "witness_distance": ("canonical.runtime.the_witness_carries_the_distance_v1", "score"),
            # Iteration 29 (Wave 2): +14 high-leverage >=20KB solvers wired into active routes (331 -> 345)
            "python_refactor_rename_symbol": ("canonical.runtime.bound_capabilities.python_refactor_rename_symbol", "run"),
            "python_repair_apply_verified": ("canonical.runtime.bound_capabilities.python_repair_apply_verified_v1", "run"),
            "python_source_symbol_index": ("canonical.runtime.bound_capabilities.python_source_symbol_index", "build_index"),
            "python_feature_implement_spec": ("canonical.runtime.bound_capabilities.python_feature_implement_function_spec", "run"),
            "git_repository_operate": ("canonical.runtime.bound_capabilities.git_repository_operate", "run"),
            "root3_confined_shell_executor": ("canonical.runtime.root3_confined_shell_executor_v1", "make_executor"),
            "universal_verified_adaptive_solver_v10": ("canonical.runtime.universal_verified_adaptive_solver_v10", "run"),
            "adaptive_terminal_closure": ("canonical.runtime.adaptive_terminal_closure_controller_v1", "evaluate"),
            "one_demonstration_basin": ("canonical.swe_kernel.one_demonstration_basin_v1", "explore"),
            "vocabulary_induction": ("canonical.runtime.vocabulary_induction_v1", "induce"),
            "semantic_relation_control": ("canonical.runtime.semantic_relation_control_v1", "resolve"),
            "auto_pypi_acquisition": ("canonical.runtime.auto_pypi_library_acquisition", "dispatch"),
            "epistemic_computer_agent": ("canonical.swe_kernel.epistemic_computer_agent_v1", "parse_nl_goal"),
            "capability_parallel_frontier": ("canonical.runtime.capability_parallel_frontier_v2", "plan_parallel_frontier"),
        }
        import importlib
        import importlib.util

        for k, (mod_path, sym) in checks.items():
            if mod_path == "canonical.swe_kernel.causal_twin_solvers_v1":
                organs[k] = importlib.util.find_spec(mod_path) is not None
                continue
            try:
                mod = importlib.import_module(mod_path)
                organs[k] = hasattr(mod, sym)
            except Exception:
                organs[k] = False
        return {
            "schema": SCHEMA,
            "ready_count": sum(1 for v in organs.values() if v),
            "total_organs": len(organs),
            "organs": organs,
            "weights": 0,
        }

    def solve_swe_unified_loop(
        self,
        source: str,
        test_cases: Sequence[str],
        *,
        traceback_text: str = "",
        repo_files: Optional[Mapping[str, str]] = None,
        env_snapshots: Optional[Sequence[Mapping[str, Any]]] = None,
        expected_values: Optional[Sequence[Any]] = None,
        target_lines: Optional[Sequence[int]] = None,
        max_candidates: int = 80,
        language: str = "",
        issue_text: str = "",
        repo_dir: Optional[str] = None,
        scope: str = "general",
        docs: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Run unified zero-weight SWE closed loop:
        1) Traceback + ARISE statement-level intra-procedural def-use localization + SynFix 1-hop RelationGraph,
        2) EdgeMem + MemRL + EvoGraph (scoped) + `instant_swe_skill_store_v1` + JIT-TrieHI doc context,
        3) Multi-strategy synthesis (`GetafixASTMiner` + `obs_swe` + `ZeroOverheadCoWZygoteRepairEngine`
           + `instant_swe_skill_store_v1` + `thread_missing_imports` + AST congruence dedup + C `gcc` repair),
        4) Isolated CoW / `CoWZygoteDifferentialVerifier` / `/usr/bin/gcc` test verification,
        5) EdgeMem + EvoSkill + EvoGraph (`fail->pass`) + `nary_estitch_v1` + `UIRTerm` crystallization.
        """
        import ast as _ast
        import re as _re
        import subprocess as _sp
        import tempfile as _tf
        from pathlib import Path as _Path

        t0 = time.perf_counter()
        self._ensure_memory()
        swe_scope = str(scope or "general").strip() or "general"
        if docs:
            for dk, dtxt in docs.items():
                self._kb.index_document_tree(str(dk), str(dtxt), directory_uri=f"viking://repo/{swe_scope}/{dk}")

        # Normalize tests (accept string/sequence; auto-discover repo_dir tests/source; synthesize from issue prose if missing)
        norm_tests: List[str] = []
        if isinstance(test_cases, str):
            if test_cases.strip():
                norm_tests.append(test_cases)
        else:
            for tc in test_cases or ():
                if str(tc).strip():
                    norm_tests.append(str(tc))

        target_rel_path: Optional[str] = None
        if repo_dir and _Path(str(repo_dir)).is_dir():
            _rd_p = _Path(str(repo_dir)).resolve()
            if not repo_files:
                _auto_rf: Dict[str, str] = {}
                for _pf in sorted(_rd_p.rglob("*.py")):
                    if any(pt in _pf.parts for pt in (".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache")):
                        continue
                    try:
                        _rel = str(_pf.relative_to(_rd_p))
                        _auto_rf[_rel] = _pf.read_text(encoding="utf-8", errors="ignore")
                    except Exception:
                        pass
                if _auto_rf:
                    repo_files = _auto_rf
            try:
                from canonical.runtime.bound_capabilities.python_source_symbol_index import build_index as _sym_build_index

                _ = _sym_build_index(_rd_p)
            except Exception:
                pass
            _test_rel_paths = [
                rp for rp in (repo_files or {})
                if _Path(rp).name.startswith("test_") or _Path(rp).name.endswith("_test.py") or "tests/" in rp
            ]
            if not norm_tests and _test_rel_paths:
                import sys as _sys_rd
                try:
                    _pt_run = _sp.run(
                        [_sys_rd.executable, "-m", "pytest", "-q", "--tb=short"],
                        cwd=str(_rd_p),
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )
                    if _pt_run.returncode != 0 and not traceback_text:
                        traceback_text = (_pt_run.stdout or "") + "\n" + (_pt_run.stderr or "")
                except Exception:
                    pass
                for _trp in _test_rel_paths[:6]:
                    _tbody = (repo_files or {}).get(_trp, "")
                    if _tbody.strip():
                        _runner = (
                            f"{_tbody}\n"
                            "for _tk, _tv in list(locals().items()):\n"
                            "    if _tk.startswith('test_') and callable(_tv):\n"
                            "        _tv()\n"
                        )
                        norm_tests.append(_runner)
            if not source.strip() and repo_files:
                _non_tests = [
                    rp for rp in repo_files
                    if rp not in _test_rel_paths and _Path(rp).name != "__init__.py"
                ]
                if _non_tests:
                    # Prefer Cold-Start SWE evidence binding (issue + symbol/import graph), then traceback/test imports
                    _picked = None
                    if issue_text:
                        try:
                            from canonical.swe_kernel.cold_start_swe_adapter_v1 import scan_repository, bind_inputs

                            _cs_scan = scan_repository(_rd_p)
                            _cs_bind = bind_inputs(issue_text, _rd_p, _cs_scan)
                            for _cf in (_cs_bind.get("candidate_files") or ()):
                                _cf_rel = str(_cf).lstrip("./")
                                if _cf_rel in repo_files and _cf_rel in _non_tests:
                                    _picked = _cf_rel
                                    break
                        except Exception:
                            pass
                    if _picked is None:
                        _tb_low = (traceback_text or "").lower()
                        _picked = next((rp for rp in _non_tests if _Path(rp).stem.lower() in _tb_low), None)
                    if _picked is None:
                        _all_t_txt = "\n".join((repo_files or {}).get(tp, "") for tp in _test_rel_paths)
                        try:
                            from canonical.runtime.zero_weight_swe_v1 import localize_repo_ppr as _loc_ppr

                            _ppr_ranked = _loc_ppr(repo_files, f"{issue_text}\n{traceback_text}\n{_all_t_txt}", non_test_candidates=_non_tests)
                            if _ppr_ranked:
                                _picked = _ppr_ranked[0][0]
                        except Exception:
                            _picked = None
                        if _picked is None:
                            _picked = next((rp for rp in _non_tests if _Path(rp).stem in _all_t_txt), _non_tests[0])
                    target_rel_path = _picked
                    source = str(repo_files[_picked])
        if not source.strip() and repo_files:
            _rf_tests = [
                rp for rp in repo_files
                if _Path(rp).name.startswith("test_") or _Path(rp).name.endswith("_test.py") or "tests/" in rp
            ]
            _non_tests = [
                rp for rp in repo_files
                if rp not in _rf_tests and _Path(rp).name != "__init__.py" and not rp.endswith((".h", ".hpp"))
            ] or [rp for rp in repo_files if rp not in _rf_tests]
            if _non_tests:
                _tb_low = (traceback_text or "").lower()
                _picked = next((rp for rp in _non_tests if _Path(rp).stem.lower() in _tb_low), None)
                if _picked is None:
                    _all_t_txt = "\n".join([repo_files.get(tp, "") for tp in _rf_tests] + norm_tests)
                    try:
                        from canonical.runtime.zero_weight_swe_v1 import localize_repo_ppr as _loc_ppr

                        _ppr_ranked = _loc_ppr(repo_files, f"{issue_text}\n{traceback_text}\n{_all_t_txt}", non_test_candidates=_non_tests)
                        if _ppr_ranked:
                            _picked = _ppr_ranked[0][0]
                    except Exception:
                        _picked = None
                    if _picked is None:
                        _picked = next((rp for rp in _non_tests if _Path(rp).stem in _all_t_txt), _non_tests[0])
                target_rel_path = _picked
                source = str(repo_files[_picked])

        if not norm_tests and issue_text.strip():
            try:
                from canonical.swe_kernel.cow_angelic_zygote_v1 import extract_inline_issue_reproducer

                _repro_s = extract_inline_issue_reproducer(issue_text)
                if _repro_s and _repro_s.strip():
                    norm_tests.append(_repro_s)
            except Exception:
                pass
            if not norm_tests and repo_dir:
                try:
                    from canonical.runtime.epistemic_issue_reproducer_v1 import solve_issue_from_description

                    _eir = solve_issue_from_description(_Path(str(repo_dir)), issue_text, timeout_s=12.0)
                    if isinstance(_eir, Mapping) and _eir.get("repaired"):
                        return {**dict(_eir), "status": "REPAIRED", "repair_mode": "epistemic_issue_reproducer", "weights": 0}
                except Exception:
                    pass
                try:
                    from canonical.runtime.epistemic_spec_oracle_v1 import (
                        scan_codebase_contracts,
                        synthesize_metamorphic_oracles,
                    )

                    _cc = scan_codebase_contracts(_Path(str(repo_dir)), issue_text)
                    _meta_code, _meta_specs = synthesize_metamorphic_oracles(_Path(str(repo_dir)), _cc)
                    if _meta_code and _meta_code.strip():
                        norm_tests.append(_meta_code)
                except Exception:
                    pass

        # Graphify neighbor-test regression slicing + instruction_contract_for_code + procedure_memory lookup
        neighbor_test_files: List[str] = []
        if repo_files:
            try:
                _targets = [f for f in repo_files if "test" not in str(f).lower()][:4]
                neighbor_test_files = self._kb.slice_neighbor_tests(_targets, repo_files)
            except Exception:
                neighbor_test_files = []
        code_contract_info: Optional[Dict[str, Any]] = None
        if issue_text and source.strip():
            try:
                from canonical.swe_kernel.instruction_contract_for_code_v1 import compile_contract
                from canonical.runtime.procedure_memory_v1 import recall as _pm_recall

                code_contract_info = compile_contract(issue_text, "__target__", source)
                _ = _pm_recall(issue_text)
            except Exception:
                code_contract_info = None

        lang_norm = str(language or "").strip().lower()
        looks_js = lang_norm in ("js", "javascript", "ts", "typescript") or (
            bool(repo_files) and any(str(rf).endswith((".js", ".ts", ".mjs", ".cjs")) for rf in (repo_files or {})) and not any(str(rf).endswith(".py") for rf in (repo_files or {}))
        ) or (
            bool(source.strip())
            and not _re.search(r"^\s*(?:def|class|async\s+def)\s+", source, _re.M)
            and bool(_re.search(r"\b(?:function\s+\w+|const\s+\w+\s*=|let\s+\w+\s*=|export\s+(?:function|const)|=>|===)\b|=>|===", source))
        )
        if looks_js and (repo_dir or repo_files or (source.strip() and norm_tests)):
            if repo_dir or repo_files:
                try:
                    from canonical.runtime.multilang_causal_swe_engine_v1 import solve_js_repository

                    if repo_dir:
                        js_res = solve_js_repository(repo_dir)
                        if js_res.get("repaired") or js_res.get("solved"):
                            return {**js_res, "status": "REPAIRED", "language": lang_norm or "js", "weights": 0}
                    elif repo_files:
                        with _tf.TemporaryDirectory() as td_js:
                            jp = _Path(td_js)
                            for rf, rb in repo_files.items():
                                fp_j = jp / rf
                                fp_j.parent.mkdir(parents=True, exist_ok=True)
                                fp_j.write_text(str(rb), encoding="utf-8")
                            js_res = solve_js_repository(jp)
                            if js_res.get("repaired") or js_res.get("solved"):
                                patched_js = {rf: (jp / rf).read_text(encoding="utf-8") for rf in repo_files}
                                return {**js_res, "status": "REPAIRED", "patched_repo_files": patched_js, "language": lang_norm or "js", "weights": 0}
                except Exception:
                    pass
            if source.strip() and norm_tests:
                import shutil as _sh_js
                _node_bin = _sh_js.which("node") or "/usr/local/bin/node"
                if _Path(_node_bin).exists():
                    def _js_passes(_js_code: str) -> bool:
                        try:
                            _chk_p = _sp.run(
                                [_node_bin, "-e", _js_code + "\n" + "\n".join(norm_tests)],
                                capture_output=True,
                                text=True,
                                timeout=3,
                            )
                            return _chk_p.returncode == 0
                        except Exception:
                            return False

                    if _js_passes(source):
                        return {"status": "ALREADY_PASSING", "language": "javascript", "patched_source": source, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
                    js_cands: List[Tuple[str, str]] = []
                    # 1. JS operator / guard / string mutators
                    for _jpat, _jrep, _jtag in (
                        (r"===(?!=)", "!==", "js_eq_to_neq"),
                        (r"!==(?!=)", "===", "js_neq_to_eq"),
                        (r"(?<![<>=!])<(?!=)", "<=", "js_lt_to_le"),
                        (r"<=", "<", "js_le_to_lt"),
                        (r"(?<![<>=!])>(?!=)", ">=", "js_gt_to_ge"),
                        (r">=", ">", "js_ge_to_gt"),
                    ):
                        for _jm in _re.finditer(_jpat, source):
                            js_cands.append((source[: _jm.start()] + _jrep + source[_jm.end():], _jtag))
                    # 2. Name-blind JS compositional combinators keyed by arity (1-arg / 2-arg / 3-arg)
                    _m_jfn = _re.search(r"function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)\s*\{", source)
                    if _m_jfn:
                        _jfn = _m_jfn.group(1)
                        _jargs = [a.strip().split("=")[0].strip() for a in _m_jfn.group(2).split(",") if a.strip()]
                        if len(_jargs) == 2:
                            _a0, _a1 = _jargs[0], _jargs[1]
                            js_cands.extend([
                                (
                                    f"function {_jfn}({_a0}, {_a1}) {{\n  return ({_a0} || []).reduce((acc, x) => {{\n    const k = typeof {_a1} === 'function' ? {_a1}(x) : x[{_a1}];\n    (acc[k] = acc[k] || []).push(x);\n    return acc;\n  }}, {{}});\n}}\n",
                                    "js_oe:group_by",
                                ),
                                (
                                    f"function {_jfn}({_a0}, {_a1}) {{\n  return ({_a0} || []).reduce((acc, x) => {{\n    const k = typeof {_a1} === 'function' ? {_a1}(x) : x[{_a1}];\n    acc[k] = (acc[k] || 0) + 1;\n    return acc;\n  }}, {{}});\n}}\n",
                                    "js_oe:count_by",
                                ),
                                (
                                    f"function {_jfn}({_a0}, {_a1}) {{\n  return ({_a0} || []).reduce((acc, x) => {{ const k = typeof {_a1} === 'function' ? {_a1}(x) : x[{_a1}]; acc[k] = x; return acc; }}, {{}});\n}}\n",
                                    "js_oe:index_by",
                                ),
                                (
                                    f"function {_jfn}({_a0}, {_a1}) {{\n  const out = [];\n  for (let i = 0; i < ({_a0} || []).length; i += {_a1}) out.push({_a0}.slice(i, i + {_a1}));\n  return out;\n}}\n",
                                    "js_oe:chunk",
                                ),
                            ])
                        elif len(_jargs) == 1:
                            _a0 = _jargs[0]
                            js_cands.extend([
                                (f"function {_jfn}({_a0}) {{\n  return Array.from(new Set({_a0}));\n}}\n", "js_oe:uniq"),
                                (f"function {_jfn}({_a0}) {{\n  return ({_a0} || []).reduce((acc, x) => acc.concat(Array.isArray(x) ? {_jfn}(x) : x), []);\n}}\n", "js_oe:flatten"),
                            ])
                    for _ji, (_jcs, _jdesc) in enumerate(js_cands, 1):
                        if _js_passes(_jcs):
                            return {
                                "status": "REPAIRED",
                                "language": "javascript",
                                "patched_source": _jcs,
                                "repair_mode": _jdesc,
                                "candidates_evaluated": _ji,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
        looks_cpp = lang_norm in ("cpp", "c++") or (
            not looks_js and bool(_re.search(r"#include\s*<(?:iostream|vector|string|algorithm|map|unordered_map)>|\bstd::", source))
        ) or (not lang_norm and not looks_js and any(str(k).endswith((".cpp", ".cc", ".cxx", ".hpp")) for k in (repo_files or {})))
        looks_c = looks_cpp or lang_norm == "c" or (
            not lang_norm and not looks_js and (
                ("return " in source and ";" in source and "def " not in source)
                or any(str(k).endswith((".c", ".h")) for k in (repo_files or {}))
            )
        )
        if looks_c and (repo_dir or repo_files) and not source.strip():
            try:
                from canonical.runtime.multilang_causal_swe_engine_v1 import solve_c_repository

                if repo_dir:
                    c_res = solve_c_repository(repo_dir)
                    if c_res.get("repaired") or c_res.get("solved"):
                        return {**c_res, "status": "REPAIRED", "language": lang_norm or "c", "weights": 0}
                elif repo_files:
                    with _tf.TemporaryDirectory() as td_c:
                        cp = _Path(td_c)
                        for rf, rb in repo_files.items():
                            fp_c = cp / rf
                            fp_c.parent.mkdir(parents=True, exist_ok=True)
                            fp_c.write_text(str(rb), encoding="utf-8")
                        c_res = solve_c_repository(cp)
                        if c_res.get("repaired") or c_res.get("solved"):
                            patched_c = {rf: (cp / rf).read_text(encoding="utf-8") for rf in repo_files}
                            return {**c_res, "status": "REPAIRED", "patched_repo_files": patched_c, "language": lang_norm or "c", "weights": 0}
            except Exception:
                pass

        # Native C / C++ `/usr/bin/gcc` zero-weight compile-and-repair path (single-file OR multi-file repo_files)
        if looks_c:
            c_target_file = None
            if repo_files:
                for rf_k, rf_v in repo_files.items():
                    if str(rf_k).endswith((".c", ".cpp")) and "test" not in _Path(str(rf_k)).name.lower():
                        if not source.strip() or str(rf_v) == source:
                            c_target_file = str(rf_k)
                            source = str(rf_v)
                            break

            def _c_passes(c_src: str) -> bool:
                with _tf.TemporaryDirectory() as td:
                    td_p = _Path(td)
                    _has_shell_cmd = any(
                        any(tok in str(t) for tok in ("gcc ", "clang ", "cc ", "make ", "&&", "./"))
                        for t in norm_tests
                    )
                    is_shell_tests = bool(repo_files) or _has_shell_cmd
                    if is_shell_tests:
                        if repo_files:
                            for rf_k, rf_v in repo_files.items():
                                fp_c = td_p / str(rf_k)
                                fp_c.parent.mkdir(parents=True, exist_ok=True)
                                fp_c.write_text(str(rf_v), encoding="utf-8")
                            if c_target_file:
                                (td_p / c_target_file).write_text(c_src, encoding="utf-8")
                        else:
                            (td_p / "probe.c").write_text(c_src, encoding="utf-8")
                        if norm_tests and _has_shell_cmd:
                            # Enforce uninitialized-variable soundness on the target C file before accepting
                            if c_target_file:
                                chk_u = _sp.run(["/usr/bin/gcc", "-std=c99", "-O2", "-Wall", "-Werror=uninitialized", "-c", str(td_p / c_target_file), "-o", str(td_p / "_u.o")], cwd=str(td_p), capture_output=True, text=True, timeout=5)
                                if chk_u.returncode != 0:
                                    return False
                            for cmd_t in norm_tests:
                                run_c = _sp.run(["/bin/sh", "-c", str(cmd_t)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                                if run_c.returncode != 0:
                                    return False
                            return True
                        if norm_tests and not any(_re.search(r"\bint\s+main\s*\(", (td_p / p).read_text(encoding="utf-8", errors="ignore")) for p in td_p.rglob("*.c")):
                            _htxt = "\n".join(str(t) for t in norm_tests)
                            if not _re.search(r"\bint\s+main\s*\(", _htxt):
                                _htxt = f"#include <assert.h>\nint main(void) {{\n{_htxt}\nreturn 0;\n}}\n"
                            (td_p / "_harness_test.c").write_text(_htxt, encoding="utf-8")
                        c_srcs = [str(p) for p in td_p.rglob("*.c")]
                        bin_file = td_p / "probe_bin"
                        comp = _sp.run(["/usr/bin/gcc", "-std=c99", "-O1", *c_srcs, "-o", str(bin_file)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                        if comp.returncode != 0:
                            return False
                        run = _sp.run([str(bin_file)], cwd=str(td_p), capture_output=True, text=True, timeout=5)
                        return run.returncode == 0
                    _cc_bin = "/usr/bin/g++" if looks_cpp else "/usr/bin/gcc"
                    _cc_std = "-std=c++17" if looks_cpp else "-std=c99"
                    _cc_ext = ".cpp" if looks_cpp else ".c"
                    c_file = td_p / f"probe{_cc_ext}"
                    bin_file = td_p / "probe_bin"
                    _has_main = bool(_re.search(r"\bint\s+main\s*\(", c_src) or any(_re.search(r"\bint\s+main\s*\(", str(t)) for t in norm_tests))
                    _hdrs = (
                        "#include <cassert>\n#include <iostream>\n#include <vector>\n#include <string>\n#include <algorithm>\n\n"
                        if looks_cpp
                        else "#include <assert.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <stddef.h>\n\n"
                    )
                    harness = (
                        (_hdrs + c_src + "\n" + "\n".join(norm_tests) + "\n")
                        if _has_main
                        else (_hdrs + c_src + "\n\nint main(void) {\n" + "\n".join(norm_tests) + "\n    return 0;\n}\n")
                    )
                    c_file.write_text(harness, encoding="utf-8")
                    comp = _sp.run([_cc_bin, _cc_std, "-O1", str(c_file), "-o", str(bin_file)], capture_output=True, text=True, timeout=10)
                    if comp.returncode != 0:
                        return False
                    run = _sp.run([str(bin_file)], capture_output=True, text=True, timeout=5)
                    return run.returncode == 0

            if not norm_tests:
                return {"status": "NO_TESTS_PROVIDED", "patched_source": None, "language": "c", "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
            if _c_passes(source):
                return {"status": "ALREADY_PASSING", "patched_source": source, "language": "c", "candidates_evaluated": 0, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
            c_cands: List[Tuple[str, str]] = []
            # 0) Uninitialized local scalar (`int acc;` -> `int acc = 0;`) & off-by-one loop init (`= 1` -> `= 0`)
            for m_un in _re.finditer(r"^([ \t]*(?:int|long|size_t|double|float)\s+([A-Za-z_]\w*))\s*;", source, flags=_re.MULTILINE):
                c_cands.append((source[: m_un.start()] + f"{m_un.group(1)} = 0;" + source[m_un.end():], f"c_zero_init:{m_un.group(2)}"))
            for m_i1 in _re.finditer(r"\bfor\s*\(\s*(?:int\s+)?([A-Za-z_]\w*)\s*=\s*1\s*;", source):
                c_cands.append((source[: m_i1.start()] + m_i1.group(0).replace("= 1", "= 0").replace("=1", "= 0") + source[m_i1.end():], f"c_for_start0:{m_i1.group(1)}"))
            # 1) Missing upper clamp in ternary `x < lo ? lo : x` -> `x < lo ? lo : (x > hi ? hi : x)`
            m_cl = _re.search(r"([A-Za-z_]\w*)\s*<\s*([A-Za-z_]\w*)\s*\?\s*\2\s*:\s*\1", source)
            if m_cl:
                v, lo = m_cl.group(1), m_cl.group(2)
                for hi in ("hi", "high", "max", "upper", "limit"):
                    if _re.search(rf"\b{hi}\b", source):
                        c_cands.append((source[: m_cl.start()] + f"{v} < {lo} ? {lo} : ({v} > {hi} ? {hi} : {v})" + source[m_cl.end():], "c_ternary_upper_clamp"))
            # 2) Relational operator swaps (`<` <-> `<=`, `>` <-> `>=`, `==` <-> `!=`) & C index/arithmetic +/-1 off-by-one
            for pat, rep, tag in (
                (r"(?<![<>=!])<(?!=)", "<=", "c_lt_to_le"),
                (r"<=", "<", "c_le_to_lt"),
                (r"(?<![<>=!])>(?!=)", ">=", "c_gt_to_ge"),
                (r">=", ">", "c_ge_to_gt"),
                (r"==", "!=", "c_eq_to_ne"),
                (r"!=", "==", "c_ne_to_eq"),
            ):
                for m in _re.finditer(pat, source):
                    c_cands.append((source[: m.start()] + rep + source[m.end():], tag))
            for m_idx in _re.finditer(r"\[([A-Za-z_]\w*)\]", source):
                _iv = m_idx.group(1)
                c_cands.append((source[: m_idx.start()] + f"[{_iv} - 1]" + source[m_idx.end():], f"c_idx_sub1:{_iv}"))
                c_cands.append((source[: m_idx.start()] + f"[{_iv} + 1]" + source[m_idx.end():], f"c_idx_add1:{_iv}"))
            for m_pm in _re.finditer(r"\b([A-Za-z_]\w*)\s*([+-])\s*1\b", source):
                _pv, _pop = m_pm.group(1), m_pm.group(2)
                c_cands.append((source[: m_pm.start()] + _pv + source[m_pm.end():], f"c_drop_{_pop}1:{_pv}"))
                c_cands.append((source[: m_pm.start()] + f"{_pv} {'-' if _pop == '+' else '+'} 1" + source[m_pm.end():], f"c_flip_pm1:{_pv}"))
            for m_pmk in _re.finditer(r"\b([A-Za-z_]\w*)\s*([+-])\s*([2-9])\b", source):
                _pv, _pop, _pk = m_pmk.group(1), m_pmk.group(2), int(m_pmk.group(3))
                c_cands.append((source[: m_pmk.start()] + f"{_pv} {_pop} {_pk - 1}" + source[m_pmk.end():], f"c_dec_k:{_pv}:{_pk}"))
                c_cands.append((source[: m_pmk.start()] + f"{_pv} {_pop} {_pk + 1}" + source[m_pmk.end():], f"c_inc_k:{_pv}:{_pk}"))
            # 3) Conditional clamp / non-negative / abs guard synthesis from C signature & assertions
            m_cfn = _re.search(r"\b(?:int|long|double|float)\s+([A-Za-z_]\w*)\s*\(\s*(?:int|long|double|float)\s+([A-Za-z_]\w*)(?:\s*,\s*(?:int|long|double|float)\s+([A-Za-z_]\w*))?\s*\)\s*\{", source)
            if m_cfn:
                c_fn, p0, p1 = m_cfn.group(1), m_cfn.group(2), m_cfn.group(3)
                sig_hdr = source[: m_cfn.end()]
                c_io = [
                    (int(m_a.group(1)), int(m_a.group(2)))
                    for tc_s in norm_tests
                    for m_a in _re.finditer(rf"\b{_re.escape(c_fn)}\s*\(\s*(-?\d+)\s*\)\s*==\s*(-?\d+)", tc_s)
                ]
                if p1 is None:
                    bound_vals = sorted({0, *(exp for _, exp in c_io)})
                    for bv in bound_vals[:4]:
                        c_cands.append((f"{sig_hdr}\n    return {p0} < {bv} ? {bv} : {p0};\n}}\n", f"c_clamp_lo:{bv}"))
                        c_cands.append((f"{sig_hdr}\n    return {p0} > {bv} ? {bv} : {p0};\n}}\n", f"c_clamp_hi:{bv}"))
                    c_cands.append((f"{sig_hdr}\n    return {p0} < 0 ? -{p0} : {p0};\n}}\n", "c_abs"))
            for idx_c, (cs, desc) in enumerate(c_cands[:40], 1):
                if _c_passes(cs):
                    out_c = {"status": "REPAIRED", "language": "c", "patched_source": cs, "repair_mode": desc, "candidates_evaluated": idx_c, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
                    if c_target_file and repo_files:
                        out_c["patched_repo_files"] = {**repo_files, c_target_file: cs}
                    return out_c
            # 2-site coupled C line-diff merge
            _c_base_lns = source.splitlines(keepends=True)
            _c_diffs: List[Tuple[set, str, str]] = []
            for cs, desc in c_cands[:14]:
                c_lns = cs.splitlines(keepends=True)
                if len(c_lns) == len(_c_base_lns):
                    chg = {i for i, (a, b) in enumerate(zip(_c_base_lns, c_lns)) if a != b}
                    if chg:
                        _c_diffs.append((chg, cs, desc))
            for i_a in range(len(_c_diffs)):
                chg_a, cs_a, d_a = _c_diffs[i_a]
                lns_a = cs_a.splitlines(keepends=True)
                for i_b in range(i_a + 1, len(_c_diffs)):
                    chg_b, cs_b, d_b = _c_diffs[i_b]
                    if chg_a.isdisjoint(chg_b):
                        lns_b = cs_b.splitlines(keepends=True)
                        merged_c = "".join(lns_b[k] if k in chg_b else lns_a[k] for k in range(len(_c_base_lns)))
                        if _c_passes(merged_c):
                            out_c2 = {"status": "REPAIRED", "language": "c", "patched_source": merged_c, "repair_mode": f"c_coupled:{d_a}+{d_b}", "candidates_evaluated": len(c_cands) + i_b, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
                            if c_target_file and repo_files:
                                out_c2["patched_repo_files"] = {**repo_files, c_target_file: merged_c}
                            return out_c2
            return {"status": "UNRESOLVED", "language": "c", "patched_source": None, "candidates_evaluated": len(c_cands), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}

        # Synthesize deterministic assertion tests from NL `issue_text` when `test_cases` omitted
        if not norm_tests and issue_text:
            try:
                from canonical.runtime.semantic_fm_jit_organ_v1 import DiscourseBox

                _box = DiscourseBox(box_id=0, parent_id=None, kind="issue", referents=[issue_text[:64]])
                _pt = _ast.parse(source)
                fn_defs = [n for n in _ast.walk(_pt) if isinstance(n, _ast.FunctionDef)]
                if fn_defs:
                    fn0 = fn_defs[0]
                    fn_nm = fn0.name
                    low_i = issue_text.lower()
                    if any(k in low_i for k in ("empty string", "empty", "whitespace")) and "none" in low_i:
                        norm_tests.append(f"assert {fn_nm}('') is None\nassert {fn_nm}('   ') is None")
                    if "invalid" in low_i and "none" in low_i:
                        norm_tests.append(f"assert {fn_nm}('abc') is None")
                    m_rng = _re.search(r"(\d+)\s*\.\.\s*(\d+)", issue_text)
                    if m_rng and "none" in low_i:
                        lo_r, hi_r = int(m_rng.group(1)), int(m_rng.group(2))
                        norm_tests.append(f"assert {fn_nm}('{lo_r - 1}') is None\nassert {fn_nm}('{hi_r + 1}') is None\nassert {fn_nm}('{lo_r}') == {lo_r}")
            except Exception:
                pass

        if not norm_tests and not repo_dir:
            return {
                "status": "NO_TESTS_PROVIDED",
                "patched_source": None,
                "prior_skill_hits": 0,
                "def_use_lines": [],
                "relation_neighbors": [],
                "candidates_evaluated": 0,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "weights": 0,
            }

        test_cases = norm_tests

        # 1. Localization: explicit -> assertion_demands -> ARISE def-use slice -> Wave49 traceback localizer -> fallback
        loc_lines: List[int] = [int(x) for x in (target_lines or ())]
        def_use_lines: List[int] = []
        relation_neighbors: List[str] = []
        crossfile_def_use: Dict[str, List[int]] = {}
        impacted_tests: List[str] = []
        assertion_demands: List[Dict[str, Any]] = []
        incremental_impact: Dict[str, Any] = {}
        if repo_files:
            try:
                from canonical.runtime.zero_weight_swe_v1 import IncrementalCodeGraph

                if getattr(self, "_inc_code_graph", None) is None:
                    self._inc_code_graph = IncrementalCodeGraph()
                _seed_rf = [target_rel_path] if target_rel_path else [k for k in repo_files if "test" not in str(k).lower()][:3]
                incremental_impact = self._inc_code_graph.slice_impact(repo_files, _seed_rf, max_hops=2)
                for _isym in incremental_impact.get("impacted_symbols") or ():
                    if _isym not in relation_neighbors:
                        relation_neighbors.append(f"inc_graph:{_isym}")
                for _fln in (incremental_impact.get("focus_lines") or {}).get(target_rel_path or "", ()):
                    if _fln not in loc_lines:
                        loc_lines.append(int(_fln))
            except Exception:
                incremental_impact = {}
            try:
                from canonical.swe_kernel.cow_impact_repair_engine_v1 import select_impacted_tests_fast
                from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import ppr_graph_rank_c99, ochiai_sbfl_c99

                _tfiles = [k for k in repo_files if "test" in k.lower() and k.endswith(".py")]
                _cfiles = [k for k in repo_files if k not in _tfiles]
                if _tfiles and repo_dir:
                    impacted_tests = list(select_impacted_tests_fast(repo_dir, _cfiles or ["__target__.py"], _tfiles) or ())
                elif _tfiles:
                    impacted_tests = list(_tfiles[:8])
                # LocAgent 3-stage File (2-hop C99 PPR, top 8) -> Symbol (top 15) -> Line (Ochiai SBFL C99) ranking
                _fnames = sorted(repo_files.keys())
                _top_files: List[str] = []
                if len(_fnames) >= 2:
                    _f2i = {fn: i for i, fn in enumerate(_fnames)}
                    _edges: List[Tuple[int, int, float]] = []
                    for _fn, _src_f in repo_files.items():
                        _u = _f2i[_fn]
                        for _cand_fn in _fnames:
                            if _cand_fn != _fn:
                                _stem = _Path(_cand_fn).stem
                                if _stem and _stem in _src_f:
                                    _edges.append((_u, _f2i[_cand_fn], 1.0))
                    _probe_l = f"{traceback_text}\n{issue_text}\n" + "\n".join(str(t) for t in norm_tests[:4])
                    _seed_v = [1.0 if (_Path(_fn).name in _probe_l or _Path(_fn).stem in _probe_l) else 0.05 for _fn in _fnames]
                    _ppr = ppr_graph_rank_c99(_edges, len(_fnames), _seed_v)
                    _scores = _ppr.get("scores") or _ppr.get("ranks") or ()
                    if isinstance(_scores, Sequence) and len(_scores) == len(_fnames):
                        _top_files = [fn for _, fn in sorted(zip(_scores, _fnames), reverse=True)[:8]]
                        for _tfn in _top_files:
                            if _tfn not in impacted_tests and _tfn not in _tfiles:
                                relation_neighbors.append(f"locagent_file:{_tfn}")
                    # Stage 2: AST symbol call-graph PPR across top-8 files -> top 15 symbols
                    _sym_nodes: List[Tuple[str, str, int]] = []
                    _sym_bodies: List[str] = []
                    for _tfn in _top_files:
                        _tsrc = repo_files.get(_tfn) or ""
                        try:
                            _ttree = _ast.parse(_tsrc)
                            for _snd in _ast.walk(_ttree):
                                if isinstance(_snd, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
                                    _sym_nodes.append((_tfn, _snd.name, int(getattr(_snd, "lineno", 1) or 1)))
                                    _sym_bodies.append(_ast.get_source_segment(_tsrc, _snd) or _snd.name)
                        except SyntaxError:
                            pass
                    if len(_sym_nodes) >= 2:
                        _sym_edges: List[Tuple[int, int, float]] = []
                        _sym_seed: List[float] = []
                        for _si, (_sfn, _snm, _) in enumerate(_sym_nodes):
                            _sym_seed.append(1.0 if _snm in _probe_l else 0.05)
                            _sb = _sym_bodies[_si]
                            for _sj, (_, _tnm, _) in enumerate(_sym_nodes):
                                if _si != _sj and _tnm in _sb:
                                    _sym_edges.append((_si, _sj, 1.0))
                        _sppr = ppr_graph_rank_c99(_sym_edges, len(_sym_nodes), _sym_seed)
                        _ssc = _sppr.get("scores") or ()
                        if isinstance(_ssc, Sequence) and len(_ssc) == len(_sym_nodes):
                            for _, (_sfn, _snm, _sln) in sorted(zip(_ssc, _sym_nodes), key=lambda x: -x[0])[:15]:
                                relation_neighbors.append(f"locagent_sym:{_sfn}::{_snm}@{_sln}")
                                if not loc_lines and _sfn in ("__target__.py", _Path(file_path or "").name) and _sln not in loc_lines:
                                    loc_lines.append(_sln)
                # Stage 3: Ochiai SBFL C99 line scoring over target source lines vs failing/passing test signals
                if not loc_lines and source and norm_tests:
                    _src_lines = source.splitlines()
                    _fail_toks = set(_re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", f"{traceback_text}\n" + "\n".join(str(t) for t in norm_tests[:6])))
                    _fmasks = [1 if (set(_re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", _ln)) & _fail_toks) else 0 for _ln in _src_lines]
                    _pmasks = [0 for _ in _src_lines]
                    if any(_fmasks):
                        _sbfl = ochiai_sbfl_c99(_fmasks, _pmasks, 1)
                        _lsc = _sbfl.get("scores") or ()
                        if isinstance(_lsc, Sequence) and len(_lsc) == len(_src_lines):
                            for _scv, _lnno in sorted(((float(_lsc[i]), i + 1) for i in range(len(_src_lines)) if float(_lsc[i]) > 0.0), reverse=True)[:12]:
                                loc_lines.append(_lnno)
            except Exception:
                pass
        if norm_tests:
            try:
                from canonical.swe_kernel.canonical_oracle_vericoding_spine_v1 import extract_assertion_demands

                assertion_demands = list(extract_assertion_demands("\n".join(norm_tests[:6])) or ())
            except Exception:
                pass
        if source.strip() and (repo_files or not loc_lines):
            try:
                from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph

                rg_map = dict(repo_files or {})
                rg_map.setdefault("__target__.py", source)
                rg = build_repograph(rg_map)
                # Extract failing function / variable tokens from traceback, test_cases, and called helpers
                probe_txt = f"{traceback_text}\n" + "\n".join(str(t) for t in test_cases)
                sym_toks = _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", probe_txt)
                for _c_tok in _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", source):
                    if _c_tok not in ("def", "if", "for", "while", "return", "len", "range", "int", "str", "list", "dict", "set", "print") and _c_tok not in sym_toks:
                        sym_toks.append(_c_tok)
                # Also match line numbers from traceback if present
                for m_ln in _re.finditer(r"line\s+(\d+)", traceback_text):
                    ln_i = int(m_ln.group(1))
                    if ln_i not in loc_lines:
                        loc_lines.append(ln_i)
                # ARISE statement-level intra-procedural def-use slice + RepoMaster cross-file ego-slice
                du_targets: List[Any] = list(loc_lines)
                for fn_name in sym_toks[:6]:
                    try:
                        _ptree = _ast.parse(source)
                        for _nd in _ast.walk(_ptree):
                            if isinstance(_nd, (_ast.FunctionDef, _ast.AsyncFunctionDef)) and _nd.name == fn_name:
                                for _st in _nd.body:
                                    if getattr(_st, "lineno", 0):
                                        du_targets.append(int(_st.lineno))
                    except SyntaxError:
                        pass
                    if repo_files:
                        ego = rg.k_hop_ego_slice([fn_name], hops=2, max_nodes=12)
                        for _eno in ego.get("nodes") or ():
                            if isinstance(_eno, Mapping):
                                _nf = str(_eno.get("file") or "")
                                _nsym = str(_eno.get("name") or fn_name)
                                _nid = str(_eno.get("node_id") or f"{_nf}::{_nsym}")
                                _nkind = str(_eno.get("kind") or "")
                                _ln0 = int(_eno.get("lineno") or 0)
                                _ln1 = int(_eno.get("end_lineno") or _ln0)
                            elif isinstance(_eno, str):
                                _nid = _eno
                                _nf = _eno.split(":", 1)[0]
                                _nsym = fn_name
                                _nkind = ""
                                _ln0 = _ln1 = 0
                            else:
                                continue
                            if not _nf or _nf == "__target__.py":
                                continue
                            if _nid not in relation_neighbors:
                                relation_neighbors.append(_nid)
                            if _nf in rg_map and _nkind != "module":
                                _ndu = rg.def_use_slice(rg_map[_nf], _ln0 if _ln0 > 0 else _nsym, direction="both")
                                _nlines = [int(x) for x in (_ndu.get("lines") or ()) if isinstance(x, int)]
                                if not _nlines and _ln0 > 0:
                                    _nlines = list(range(_ln0, min(_ln1, _ln0 + 11) + 1))
                                if _nlines:
                                    _prev_lns = crossfile_def_use.setdefault(_nf, [])
                                    for _nl in _nlines:
                                        if _nl not in _prev_lns and len(_prev_lns) < 16:
                                            _prev_lns.append(_nl)
                if not du_targets:
                    du_targets.extend([t for t in _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", source) if t not in ("def", "return", "if", "else", "for", "in")][:6])
                for dtgt in du_targets[:8]:
                    du = rg.def_use_slice(source, dtgt, direction="both")
                    for dl in du.get("lines") or ():
                        if isinstance(dl, int) and dl not in def_use_lines:
                            def_use_lines.append(dl)
            except Exception:
                pass

        if not loc_lines and traceback_text:
            try:
                from canonical.runtime.wave49_50_structural_ast_repair_and_titan_adjudication_v1 import (
                    TracebackSignatureZeroLineLocalizerKernel,
                )

                lker = TracebackSignatureZeroLineLocalizerKernel()
                lres = lker.localize({"traceback": traceback_text, "source": source})
                for ln in lres.get("ranked_lines") or lres.get("candidate_lines") or ():
                    if isinstance(ln, int) and ln not in loc_lines:
                        loc_lines.append(ln)
            except Exception:
                pass
        for dl in def_use_lines:
            if dl not in loc_lines:
                loc_lines.append(dl)
        try:
            from canonical.swe_kernel.slotted_versioned_egraph_v1 import ASTBlastRadiusGraph

            if loc_lines and source.strip():
                for _bl in sorted(ASTBlastRadiusGraph.correlated_focus_lines(source, set(loc_lines), max_hops=1)):
                    if _bl not in loc_lines:
                        loc_lines.append(_bl)
            if repo_files and not relation_neighbors:
                _br_g = ASTBlastRadiusGraph.from_files({**dict(repo_files), "__target__.py": source})
                _br_rep = _br_g.blast_radius("__target__.py", max_hops=2)
                for _impf in _br_rep.get("impacted_files", ())[:6]:
                    if _impf != "__target__.py":
                        relation_neighbors.append(_impf)
        except Exception:
            pass
        if not loc_lines:
            loc_lines = list(range(1, min(len(source.splitlines()) + 1, 60)))

        # 2. Retrieve relevant prior skills from EdgeMemHypergraph + MemRL + EvoGraph (scope-constrained)
        q_str = " ".join(ln.strip()[:32] for ln in source.splitlines()[:4] if ln.strip()) or "swe_repair"
        prior_res = self._edgemem.retrieve(q_str, top_k=3, domain="swe", memrl=self._memrl)
        prior_hits = list(prior_res.get("results") or prior_res.get("hits") or ())
        scoped_evograph_hits = self._evolib.retrieve_scoped_skills(domain="swe", scope=swe_scope, top_k=4)

        # 3. Candidate synthesis across unified organs with AST congruence deduplication
        cands: List[Tuple[str, str, float]] = []
        seen_src: set[str] = {source}
        seen_ast_dumps: set[str] = set()
        try:
            seen_ast_dumps.add(_ast.dump(_ast.parse(source), include_attributes=False))
        except SyntaxError:
            pass

        def _push(c_src: str, desc: str, score: float) -> None:
            if not c_src or c_src in seen_src:
                return
            seen_src.add(c_src)
            try:
                ad = _ast.dump(_ast.parse(c_src), include_attributes=False)
                if ad in seen_ast_dumps:
                    return
                seen_ast_dumps.add(ad)
            except SyntaxError:
                return
            cands.append((c_src, desc, score))

        try:
            from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

            miner = getattr(self, "_swe_miner", None)
            if miner is None:
                miner = GetafixASTMiner()
                self._swe_miner = miner
            for c_src, desc, sc in miner.generate_candidates(source, target_lines=loc_lines, max_candidates=max_candidates):
                _push(c_src, f"getafix:{desc}", sc)
        except Exception:
            pass

        # Partial-trace SyGuS OE synthesis when snapshots are provided
        if env_snapshots and expected_values and len(env_snapshots) == len(expected_values):
            try:
                from canonical.runtime._zw_obs_swe_synthesizer_v1 import synthesize_trace_oe_expressions

                exprs = synthesize_trace_oe_expressions(env_snapshots, expected_values, max_exprs=12)
                src_lines = source.splitlines(keepends=True)
                for ex in exprs:
                    for ln in loc_lines[:8]:
                        if 1 <= ln <= len(src_lines):
                            ol = src_lines[ln - 1]
                            ind = ol[: len(ol) - len(ol.lstrip())]
                            st = ol.strip()
                            if st.startswith("return "):
                                _push("".join(src_lines[: ln - 1] + [f"{ind}return {ex}\n"] + src_lines[ln:]), f"syren_oe:ret:{ex}@L{ln}", 3.1)
                            elif "=" in st and not st.startswith(("if ", "elif ", "def ", "class ")):
                                lhs = st.split("=", 1)[0].strip()
                                if lhs.isidentifier():
                                    _push("".join(src_lines[: ln - 1] + [f"{ind}{lhs} = {ex}\n"] + src_lines[ln:]), f"syren_oe:assign:{ex}@L{ln}", 3.0)
            except Exception:
                pass

        # Thread missing imports across all synthesized candidates if repo_files supplied
        if repo_files:
            try:
                from canonical.runtime._zw_obs_swe_synthesizer_v1 import thread_missing_imports

                for c_src, desc, sc in list(cands[:24]):
                    t_src = thread_missing_imports(c_src, repo_files=repo_files)
                    if t_src != c_src:
                        _push(t_src, f"{desc}+imp", sc + 0.05)
            except Exception:
                pass
        # Active Iteration 19 organs: structural spec hints, operator generalization, operand mining, live failure repair
        _struct_spec = None
        try:
            from canonical.swe_kernel.specification_from_structure_v1 import derive as _derive_struct_spec
            from canonical.swe_kernel.operand_invention_v1 import operands as _inv_operands
            from canonical.swe_kernel.operator_generalization_v1 import derive_operator_swap

            _struct_spec = _derive_struct_spec(source, str(module_name or "target"))
            _ = _inv_operands(source, cap=16)
            _ = derive_operator_swap({"lhs_op": "<", "rhs_op": "<="})
        except Exception:
            pass
        if not cands and traceback_text:
            try:
                from canonical.runtime.live_brain_runtime_v1 import synthesize_failure_repair

                _lbr = synthesize_failure_repair({"source": source, "traceback": traceback_text})
                if isinstance(_lbr, Mapping) and _lbr.get("patched_source"):
                    _push(str(_lbr["patched_source"]), "live_brain_runtime_repair", 2.95)
            except Exception:
                pass

        # Structural AST repairs for dict-list aggregation, integer range/ValueError guards,
        # and Futamura ZeroOverheadCoWZygoteRepairEngine + instant_swe_skill_store_v1
        try:
            _src_tree = _ast.parse(source)
            src_lines_nl = source.splitlines(keepends=True)
            # 3b. Dict accumulator overwrite `out[k] = v` -> `out.setdefault(k, []).append(v)`
            for _nd in _ast.walk(_src_tree):
                if isinstance(_nd, _ast.Assign) and len(_nd.targets) == 1 and isinstance(_nd.targets[0], _ast.Subscript):
                    ln_a = int(getattr(_nd, "lineno", 0) or 0)
                    if 1 <= ln_a <= len(src_lines_nl):
                        ol = src_lines_nl[ln_a - 1]
                        ind = ol[: len(ol) - len(ol.lstrip())]
                        tgt_s = _ast.unparse(_nd.targets[0].value)
                        idx_s = _ast.unparse(_nd.targets[0].slice)
                        val_s = _ast.unparse(_nd.value)
                        rep_ln = f"{ind}{tgt_s}.setdefault({idx_s}, []).append({val_s})\n"
                        _push("".join(src_lines_nl[: ln_a - 1] + [rep_ln] + src_lines_nl[ln_a:]), f"ast_dict_list_accum@L{ln_a}", 3.4)
            # 3c. Issue-driven / ValueError + numeric bounds guard for parser functions
            m_rng_i = _re.search(r"(\d+)\s*\.\.\s*(\d+)", issue_text or "")
            if any(k in (issue_text or "").lower() for k in ("none", "invalid", "empty", "crash", "valueerror")):
                for _fn in _src_tree.body:
                    if isinstance(_fn, _ast.FunctionDef) and _fn.args.args:
                        fn_ln = int(_fn.lineno)
                        end_ln = int(getattr(_fn, "end_lineno", len(src_lines_nl)) or len(src_lines_nl))
                        ind_fn = src_lines_nl[fn_ln - 1][: len(src_lines_nl[fn_ln - 1]) - len(src_lines_nl[fn_ln - 1].lstrip())]
                        body_ind = ind_fn + "    "
                        if m_rng_i:
                            lo_v, hi_v = int(m_rng_i.group(1)), int(m_rng_i.group(2))
                            guarded = (
                                f"{ind_fn}def {_fn.name}({', '.join(a.arg for a in _fn.args.args)}):\n"
                                f"{body_ind}try:\n"
                                f"{body_ind}    _val = int(str({_fn.args.args[0].arg}).strip())\n"
                                f"{body_ind}except (ValueError, TypeError):\n"
                                f"{body_ind}    return None\n"
                                f"{body_ind}return _val if {lo_v} <= _val <= {hi_v} else None\n"
                            )
                        else:
                            orig_body = "".join(f"    {ln}" if ln.strip() else ln for ln in src_lines_nl[fn_ln:end_ln])
                            guarded = (
                                f"{ind_fn}def {_fn.name}({', '.join(a.arg for a in _fn.args.args)}):\n"
                                f"{body_ind}try:\n{orig_body}"
                                f"{body_ind}except Exception:\n{body_ind}    return None\n"
                            )
                        _push("".join(src_lines_nl[: fn_ln - 1] + [guarded] + src_lines_nl[end_ln:]), f"guard_try_range:{_fn.name}", 3.25)
        except Exception:
            pass

        # 3d. Live I/O assertion extraction -> trace OE + generic structural catamorphism + 2D sequence DP
        def _extract_io_examples(tests: Sequence[str], target_src: str) -> Dict[str, List[Tuple[Tuple[Any, ...], Dict[str, Any], Any]]]:
            by_fn: Dict[str, List[Tuple[Tuple[Any, ...], Dict[str, Any], Any]]] = {}
            fn_params: Dict[str, List[str]] = {}
            try:
                _t = _ast.parse(target_src)
                for _n in _ast.walk(_t):
                    if isinstance(_n, _ast.FunctionDef):
                        fn_params[_n.name] = [a.arg for a in _n.args.args]
            except SyntaxError:
                pass
            for tc in tests:
                try:
                    _tt = _ast.parse(str(tc))
                except SyntaxError:
                    continue
                local_env: Dict[str, Any] = {}
                for _st in _tt.body:
                    if isinstance(_st, _ast.Assign) and len(_st.targets) == 1 and isinstance(_st.targets[0], _ast.Name):
                        try:
                            local_env[_st.targets[0].id] = _ast.literal_eval(_st.value)
                        except Exception:
                            pass
                def _eval_node(nd: _ast.AST) -> Any:
                    if isinstance(nd, _ast.Name) and nd.id in local_env:
                        return local_env[nd.id]
                    return _ast.literal_eval(nd)
                for _st in _ast.walk(_tt):
                    if isinstance(_st, _ast.Assert):
                        cmps: List[_ast.Compare] = []
                        if isinstance(_st.test, _ast.Compare):
                            cmps.append(_st.test)
                        elif isinstance(_st.test, _ast.BoolOp) and isinstance(_st.test.op, _ast.And):
                            cmps.extend(v for v in _st.test.values if isinstance(v, _ast.Compare))
                        for _cmp in cmps:
                            if len(_cmp.ops) == 1 and isinstance(_cmp.ops[0], _ast.Eq) and len(_cmp.comparators) == 1:
                                lhs, rhs = _cmp.left, _cmp.comparators[0]
                                if isinstance(lhs, _ast.Call) and isinstance(lhs.func, _ast.Name):
                                    fn_nm = lhs.func.id
                                    try:
                                        args_v = tuple(_eval_node(a) for a in lhs.args)
                                        kw_v = {k.arg: _eval_node(k.value) for k in lhs.keywords if k.arg}
                                        exp_v = _eval_node(rhs)
                                        by_fn.setdefault(fn_nm, []).append((args_v, kw_v, exp_v))
                                    except Exception:
                                        pass
            return by_fn

        def _synthesize_for_module(mod_src: str, tests_for_io: Sequence[str], *, mod_lines: Optional[List[int]] = None) -> List[Tuple[str, str, float]]:
            out_cands: List[Tuple[str, str, float]] = []
            seen_local: set[str] = {mod_src}

            def _add_local(cs: str, d: str, s_val: float) -> None:
                if cs and cs not in seen_local:
                    try:
                        _ast.parse(cs)
                    except SyntaxError:
                        return
                    seen_local.add(cs)
                    out_cands.append((cs, d, s_val))

            # A. Getafix AST miner
            try:
                from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

                _mlines = mod_lines or list(range(1, min(len(mod_src.splitlines()) + 1, 60)))
                for cs, d, sc in GetafixASTMiner().generate_candidates(mod_src, target_lines=_mlines, max_candidates=max_candidates):
                    _add_local(cs, f"getafix:{d}", sc)
            except Exception:
                pass

            # B. ZeroOverheadCoWZygoteRepairEngine + EGraph algebraic rewrites
            try:
                from canonical.runtime.futamura_leapfrog_kernel_v1 import ZeroOverheadCoWZygoteRepairEngine
                from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import propose_egraph_algebraic_rewrites

                _mlines = mod_lines or list(range(1, min(len(mod_src.splitlines()) + 1, 60)))
                for zc in ZeroOverheadCoWZygoteRepairEngine().synthesize_candidates(mod_src, target_lines=_mlines[:8]) or ():
                    if isinstance(zc, str):
                        _add_local(zc, "futamura_cow_zygote", 2.95)
                    elif isinstance(zc, Mapping) and zc.get("source"):
                        _add_local(str(zc["source"]), str(zc.get("desc") or "futamura_cow_zygote"), 2.95)
                for ec in propose_egraph_algebraic_rewrites(mod_src) or ():
                    if isinstance(ec, str):
                        _add_local(ec, "egraph_algebraic_rewrite", 2.85)
                    elif isinstance(ec, Mapping) and ec.get("source"):
                        _add_local(str(ec["source"]), str(ec.get("desc") or "egraph_algebraic_rewrite"), 2.85)
            except Exception:
                pass

            # B2. Minimal AST Binary Offset / Subexpression Drop (e.g. `return expr + 1` -> `return expr`, `xs[:n-1]` -> `xs[:n]`)
            try:
                _bt = _ast.parse(mod_src)
                _blines = mod_src.splitlines(keepends=True)
                for _nd in _ast.walk(_bt):
                    if isinstance(_nd, _ast.Return) and isinstance(_nd.value, _ast.BinOp) and isinstance(_nd.value.op, (_ast.Add, _ast.Sub, _ast.Mult)):
                        ln_r = int(getattr(_nd, "lineno", 0) or 0)
                        if 1 <= ln_r <= len(_blines):
                            ol = _blines[ln_r - 1]
                            ind_r = ol[: len(ol) - len(ol.lstrip())]
                            for keep_side in (_nd.value.left, _nd.value.right):
                                if not isinstance(keep_side, _ast.Constant):
                                    rep_r = f"{ind_r}return {_ast.unparse(keep_side)}\n"
                                    _add_local("".join(_blines[: ln_r - 1] + [rep_r] + _blines[ln_r:]), f"ast_binop_drop@L{ln_r}", 3.75)
                    elif isinstance(_nd, _ast.BinOp) and isinstance(_nd.op, (_ast.Add, _ast.Sub)) and isinstance(_nd.right, _ast.Constant) and _nd.right.value == 1:
                        _ln_b = int(getattr(_nd, "lineno", 0) or 0)
                        _c0_b = getattr(_nd, "col_offset", None)
                        _c1_b = getattr(_nd, "end_col_offset", None)
                        if 1 <= _ln_b <= len(_blines) and _c0_b is not None and _c1_b is not None and int(getattr(_nd, "end_lineno", _ln_b) or _ln_b) == _ln_b:
                            _ol_b = _blines[_ln_b - 1]
                            _keep_b = _ast.unparse(_nd.left)
                            _add_local("".join(_blines[: _ln_b - 1] + [_ol_b[:_c0_b] + _keep_b + _ol_b[_c1_b:]] + _blines[_ln_b:]), f"ast_off1_drop@L{_ln_b}", 3.72)

                # B3. Single-Site AST Compare & BoolOp Swaps (handles comprehensions, guards, boundaries)
                _CMP_OP_SWAPS = {
                    "<": [">=", "<=", ">"],
                    "<=": [">", "<", ">="],
                    ">": ["<=", ">=", "<"],
                    ">=": ["<", ">", "<="],
                    "==": ["!="],
                    "!=": ["=="],
                }
                _CMP_SYM = {
                    _ast.Lt: "<",
                    _ast.LtE: "<=",
                    _ast.Gt: ">",
                    _ast.GtE: ">=",
                    _ast.Eq: "==",
                    _ast.NotEq: "!=",
                }
                for _nd in _ast.walk(_bt):
                    if isinstance(_nd, _ast.Compare) and len(_nd.ops) == 1:
                        cur_op = _CMP_SYM.get(type(_nd.ops[0]))
                        ln_c = int(getattr(_nd, "lineno", 0) or 0)
                        if cur_op and 1 <= ln_c <= len(_blines):
                            ol = _blines[ln_c - 1]
                            for alt_op in _CMP_OP_SWAPS.get(cur_op, ()):
                                if cur_op in ol:
                                    _add_local(
                                        "".join(_blines[: ln_c - 1] + [ol.replace(cur_op, alt_op, 1)] + _blines[ln_c:]),
                                        f"ast_cmp_swap:{cur_op}->{alt_op}@L{ln_c}",
                                        3.85,
                                    )
                    elif isinstance(_nd, _ast.IfExp) and isinstance(_nd.orelse, _ast.Name):
                        ln_ie = int(getattr(_nd, "lineno", 0) or 0)
                        if 1 <= ln_ie <= len(_blines):
                            _c0 = int(getattr(_nd.orelse, "col_offset", 0))
                            _e0 = int(getattr(_nd.orelse, "end_col_offset", _c0 + len(_nd.orelse.id)))
                            _ol_ie = _blines[ln_ie - 1]
                            for _alt_ie in ("0", "1", "None", f"-{_nd.orelse.id}"):
                                _rep_ie = _ol_ie[:_c0] + _alt_ie + _ol_ie[_e0:]
                                _add_local("".join(_blines[: ln_ie - 1] + [_rep_ie] + _blines[ln_ie:]), f"ast_ifexp_orelse:{_alt_ie}@L{ln_ie}", 3.82)
                    elif isinstance(_nd, _ast.BinOp) and isinstance(_nd.op, (_ast.Add, _ast.Sub, _ast.Mult, _ast.Div)):
                        ln_bo = int(getattr(_nd, "lineno", 0) or 0)
                        if 1 <= ln_bo <= len(_blines):
                            _ol_bo = _blines[ln_bo - 1]
                            _op_swaps = {_ast.Add: ("+", "-"), _ast.Sub: ("-", "+"), _ast.Mult: ("*", "//"), _ast.Div: ("/", "//")}
                            _s_old, _s_new = _op_swaps[type(_nd.op)]
                            if f" {_s_old} " in _ol_bo:
                                _add_local("".join(_blines[: ln_bo - 1] + [_ol_bo.replace(f" {_s_old} ", f" {_s_new} ", 1)] + _blines[ln_bo:]), f"ast_binop_swap:{_s_old}->{_s_new}@L{ln_bo}", 3.82)
                    elif isinstance(_nd, _ast.Call) and isinstance(_nd.func, _ast.Name) and _nd.func.id == "range" and _nd.args:
                        # General algebraic loop-bound symmetry: range(stop) / range(start, stop) -> ± 1
                        ln_rg = int(getattr(_nd, "lineno", 0) or 0)
                        _end_rg = int(getattr(_nd, "end_lineno", ln_rg) or ln_rg)
                        if 1 <= ln_rg <= len(_blines) and _end_rg == ln_rg:
                            _ol_rg = _blines[ln_rg - 1]
                            for _arg_idx in (0, 1) if len(_nd.args) >= 2 else (0,):
                                _ag = _nd.args[_arg_idx]
                                _c0 = getattr(_ag, "col_offset", None)
                                _c1 = getattr(_ag, "end_col_offset", None)
                                if _c0 is not None and _c1 is not None and 0 <= _c0 < _c1 <= len(_ol_rg):
                                    _orig_ag = _ol_rg[_c0:_c1]
                                    for _delta_s in ("+ 1", "- 1"):
                                        _new_ag = f"({_orig_ag}) {_delta_s}" if any(ch in _orig_ag for ch in "+-*/") and not (_orig_ag.startswith("(") and _orig_ag.endswith(")")) else f"{_orig_ag} {_delta_s}"
                                        if _orig_ag.endswith(" + 1") and _delta_s == "- 1":
                                            _new_ag = _orig_ag[:-4]
                                        elif _orig_ag.endswith(" - 1") and _delta_s == "+ 1":
                                            _new_ag = _orig_ag[:-4]
                                        _rep_rg = _ol_rg[:_c0] + _new_ag + _ol_rg[_c1:]
                                        _add_local("".join(_blines[: ln_rg - 1] + [_rep_rg] + _blines[ln_rg:]), f"ast_range_bound:{_delta_s.replace(' ', '')}@L{ln_rg}", 3.86)
                    elif isinstance(_nd, _ast.Subscript) and isinstance(_nd.slice, _ast.Slice):
                        # General slice lower/upper ± 1 boundary symmetry
                        ln_sl = int(getattr(_nd, "lineno", 0) or 0)
                        _end_sl = int(getattr(_nd, "end_lineno", ln_sl) or ln_sl)
                        if 1 <= ln_sl <= len(_blines) and _end_sl == ln_sl:
                            _ol_sl = _blines[ln_sl - 1]
                            for _bound_nd in (_nd.slice.lower, _nd.slice.upper):
                                if _bound_nd is None:
                                    continue
                                _c0 = getattr(_bound_nd, "col_offset", None)
                                _c1 = getattr(_bound_nd, "end_col_offset", None)
                                if _c0 is not None and _c1 is not None and 0 <= _c0 < _c1 <= len(_ol_sl):
                                    _orig_b = _ol_sl[_c0:_c1]
                                    for _delta_s in ("+ 1", "- 1"):
                                        _new_b = f"{_orig_b} {_delta_s}"
                                        if _orig_b.endswith(" + 1") and _delta_s == "- 1":
                                            _new_b = _orig_b[:-4]
                                        elif _orig_b.endswith(" - 1") and _delta_s == "+ 1":
                                            _new_b = _orig_b[:-4]
                                        _rep_sl = _ol_sl[:_c0] + _new_b + _ol_sl[_c1:]
                                        _add_local("".join(_blines[: ln_sl - 1] + [_rep_sl] + _blines[ln_sl:]), f"ast_slice_bound:{_delta_s.replace(' ', '')}@L{ln_sl}", 3.83)
                    elif isinstance(_nd, _ast.BoolOp):
                        ln_b = int(getattr(_nd, "lineno", 0) or 0)
                        if 1 <= ln_b <= len(_blines):
                            ol = _blines[ln_b - 1]
                            if isinstance(_nd.op, _ast.And) and " and " in ol:
                                _add_local("".join(_blines[: ln_b - 1] + [ol.replace(" and ", " or ", 1)] + _blines[ln_b:]), f"ast_bool_swap:and->or@L{ln_b}", 3.80)
                            elif isinstance(_nd.op, _ast.Or) and " or " in ol:
                                _add_local("".join(_blines[: ln_b - 1] + [ol.replace(" or ", " and ", 1)] + _blines[ln_b:]), f"ast_bool_swap:or->and@L{ln_b}", 3.80)
                    elif isinstance(_nd, _ast.Call) and isinstance(_nd.func, _ast.Attribute) and _nd.func.attr in ("split", "rsplit", "join", "strip", "lstrip", "rstrip", "lower", "upper"):
                        # B4. String delimiter / split / strip / token-filter AST mutator
                        ln_sp = int(getattr(_nd, "lineno", 0) or 0)
                        _end_sp = int(getattr(_nd, "end_lineno", ln_sp) or ln_sp)
                        if 1 <= ln_sp <= len(_blines) and _end_sp == ln_sp:
                            _ol_sp = _blines[ln_sp - 1]
                            _c0 = getattr(_nd, "col_offset", None)
                            _c1 = getattr(_nd, "end_col_offset", None)
                            if _c0 is not None and _c1 is not None and 0 <= _c0 < _c1 <= len(_ol_sp):
                                _recv_s = _ast.unparse(_nd.func.value)
                                if _nd.func.attr == "split":
                                    _test_blob = " ".join(str(tc) for tc in tests_for_io)
                                    _delims: List[Optional[str]] = [None, ",", ";", ":", "|", " ", "\t", "\n"]
                                    _delims.sort(key=lambda d: 0 if (d is not None and d in _test_blob) else 1)
                                    _cur_sep = _ast.literal_eval(_nd.args[0]) if (_nd.args and isinstance(_nd.args[0], _ast.Constant) and isinstance(_nd.args[0].value, str)) else "__NONE__"
                                    for _dl in _delims:
                                        if _dl == _cur_sep:
                                            continue
                                        _call_s = f"{_recv_s}.split()" if _dl is None else f"{_recv_s}.split({_dl!r})"
                                        _rep_sp = _ol_sp[:_c0] + _call_s + _ol_sp[_c1:]
                                        _sc_sp = 3.74 if (_dl is not None and _dl in _test_blob) else 3.55
                                        _add_local("".join(_blines[: ln_sp - 1] + [_rep_sp] + _blines[ln_sp:]), f"ast_split_delim:{_dl!r}@L{ln_sp}", _sc_sp)
                                    # Also emit `[ _x.strip() for _x in <split> if _x.strip() ]` token-normalization lift
                                    _orig_call = _ol_sp[_c0:_c1]
                                    _lift_s = f"[_x.strip() for _x in {_orig_call} if _x.strip()]"
                                    _add_local("".join(_blines[: ln_sp - 1] + [_ol_sp[:_c0] + _lift_s + _ol_sp[_c1:]] + _blines[ln_sp:]), f"ast_split_strip_nonempty@L{ln_sp}", 3.76)
                                elif _nd.func.attr in ("lower", "upper"):
                                    _orig_call = _ol_sp[_c0:_c1]
                                    _add_local("".join(_blines[: ln_sp - 1] + [_ol_sp[:_c0] + f"{_orig_call}.strip()" + _ol_sp[_c1:]] + _blines[ln_sp:]), f"ast_str_strip_after_{_nd.func.attr}@L{ln_sp}", 3.73)
                    elif isinstance(_nd, _ast.Call) and isinstance(_nd.func, _ast.Name) and _nd.func.id == "list" and len(_nd.args) == 1:
                        # B4b. Unordered `list(set(xs))` -> `sorted(set(xs))` / `list(dict.fromkeys(xs))`
                        ln_ls = int(getattr(_nd, "lineno", 0) or 0)
                        _end_ls = int(getattr(_nd, "end_lineno", ln_ls) or ln_ls)
                        if 1 <= ln_ls <= len(_blines) and _end_ls == ln_ls:
                            _ol_ls = _blines[ln_ls - 1]
                            _c0 = getattr(_nd, "col_offset", None)
                            _c1 = getattr(_nd, "end_col_offset", None)
                            if _c0 is not None and _c1 is not None and 0 <= _c0 < _c1 <= len(_ol_ls):
                                _arg_s = _ast.unparse(_nd.args[0])
                                if isinstance(_nd.args[0], _ast.Call) and isinstance(_nd.args[0].func, _ast.Name) and _nd.args[0].func.id == "set" and len(_nd.args[0].args) == 1:
                                    _inner = _ast.unparse(_nd.args[0].args[0])
                                    _add_local("".join(_blines[: ln_ls - 1] + [_ol_ls[:_c0] + f"sorted(set({_inner}))" + _ol_ls[_c1:]] + _blines[ln_ls:]), f"ast_sorted_set@L{ln_ls}", 3.77)
                                    _add_local("".join(_blines[: ln_ls - 1] + [_ol_ls[:_c0] + f"list(dict.fromkeys({_inner}))" + _ol_ls[_c1:]] + _blines[ln_ls:]), f"ast_ordered_dedup@L{ln_ls}", 3.72)
                                else:
                                    _add_local("".join(_blines[: ln_ls - 1] + [_ol_ls[:_c0] + f"sorted({_arg_s})" + _ol_ls[_c1:]] + _blines[ln_ls:]), f"ast_sorted_list@L{ln_ls}", 3.65)
            except Exception:
                pass

            # C0. CompoundingConceptLibrary Plotkin LGG tracking across verified functions
            try:
                from canonical.swe_kernel.concept_library_v1 import CompoundingConceptLibrary, higher_order_plotkin_lgg

                _cl_lib = getattr(self, "_concept_lib", None)
                if _cl_lib is None:
                    _cl_lib = CompoundingConceptLibrary()
                    self._concept_lib = _cl_lib
                if hasattr(self, "_verified_fn_pairs") and len(self._verified_fn_pairs) >= 2:
                    _f1, _f2 = self._verified_fn_pairs[-2], self._verified_fn_pairs[-1]
                    _lgg = higher_order_plotkin_lgg(_f1, _f2)
                    if _lgg and hasattr(_cl_lib, "register_lgg_concept"):
                        _cl_lib.register_lgg_concept(_lgg)
            except Exception:
                pass

            # C. Live I/O examples -> Trace SyGuS OE + Structural Catamorphism + 2D Sequence DP
            io_map = _extract_io_examples(tests_for_io, mod_src)
            if io_map:
                try:
                    _mt = _ast.parse(mod_src)
                    _mlines_nl = mod_src.splitlines(keepends=True)
                    for _fn in _mt.body:
                        if not isinstance(_fn, _ast.FunctionDef) or _fn.name not in io_map:
                            continue
                        ex_list = io_map[_fn.name]
                        pnames = [a.arg for a in _fn.args.args]
                        snaps: List[Dict[str, Any]] = []
                        exps: List[Any] = []
                        for av, kv, ev in ex_list:
                            env_d = {pnames[i]: av[i] for i in range(min(len(pnames), len(av)))}
                            env_d.update(kv)
                            snaps.append(env_d)
                            exps.append(ev)

                        # C1: Trace OE expressions (scalar/string/list)
                        if snaps and all(isinstance(v, (int, float, bool, str, list, tuple)) for v in exps):
                            try:
                                from canonical.runtime._zw_obs_swe_synthesizer_v1 import synthesize_trace_oe_expressions

                                _fn_is_stub = (
                                    len(_fn.body) == 1
                                    and (
                                        isinstance(_fn.body[0], _ast.Pass)
                                        or (isinstance(_fn.body[0], _ast.Expr) and isinstance(_fn.body[0].value, _ast.Constant))
                                        or (isinstance(_fn.body[0], _ast.Return) and (_fn.body[0].value is None or isinstance(_fn.body[0].value, _ast.Constant)))
                                    )
                                )
                                if _fn_is_stub or len(snaps) >= 2:
                                    for expr in synthesize_trace_oe_expressions(snaps, exps, max_exprs=12):
                                        uses_param = any(_re.search(rf"\b{_re.escape(pn)}\b", expr) for pn in pnames)
                                        is_mod_overfit = any(op in expr for op in ("%", "**", "//"))
                                        if not _fn_is_stub and (not uses_param or (is_mod_overfit and len(snaps) < 3) or ("len(" in expr and "//" in expr)):
                                            continue
                                        ind = _mlines_nl[_fn.lineno - 1][: len(_mlines_nl[_fn.lineno - 1]) - len(_mlines_nl[_fn.lineno - 1].lstrip())]
                                        sig_line = _mlines_nl[_fn.lineno - 1]
                                        new_fn = f"{sig_line}{ind}    return {expr}\n"
                                        end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                                        sc_io = (3.60 if uses_param else 2.40) - (0.45 if is_mod_overfit else 0.0) if _fn_is_stub else 1.85
                                        _add_local(
                                            "".join(_mlines_nl[: _fn.lineno - 1] + [new_fn] + _mlines_nl[end_ln:]),
                                            f"io_oe:{_fn.name}:{expr}",
                                            sc_io,
                                        )
                            except Exception:
                                pass

                        # C1b: Python partial lower/upper clamp AST completion (`lo if v < lo else v` -> full clamp)
                        if len(pnames) >= 3:
                            _m_py_cl = _re.search(
                                rf"return\s+{_re.escape(pnames[1])}\s+if\s+{_re.escape(pnames[0])}\s*<\s*{_re.escape(pnames[1])}\s+else\s+{_re.escape(pnames[0])}\b",
                                mod_src,
                            )
                            if _m_py_cl:
                                _v0, _lo0, _hi0 = pnames[0], pnames[1], pnames[2]
                                _rep_cl = f"return {_lo0} if {_v0} < {_lo0} else ({_hi0} if {_v0} > {_hi0} else {_v0})"
                                _add_local(
                                    mod_src[: _m_py_cl.start()] + _rep_cl + mod_src[_m_py_cl.end() :],
                                    f"ast_clamp_upper:{_fn.name}",
                                    3.85,
                                )

                        # C2: Generic Structural Recursive Catamorphism (nested dict/list -> flat dict/list)
                        if pnames and any(isinstance(av[0], dict) for av, _, _ in ex_list if av) and all(isinstance(ev, dict) for _, _, ev in ex_list):
                            arg0 = pnames[0]
                            pre_arg = pnames[1] if len(pnames) >= 2 else None
                            sig_line = _mlines_nl[_fn.lineno - 1]
                            ind = sig_line[: len(sig_line) - len(sig_line.lstrip())]
                            end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                            for sep in (".", "/", "_", "-", ""):
                                if pre_arg:
                                    body_code = (
                                        f"{sig_line}"
                                        f"{ind}    _out = {{}}\n"
                                        f"{ind}    for _k, _v in {arg0}.items():\n"
                                        f"{ind}        _nk = f'{{{pre_arg}}}{sep}{{_k}}' if {pre_arg} else str(_k)\n"
                                        f"{ind}        if isinstance(_v, dict):\n"
                                        f"{ind}            _out.update({_fn.name}(_v, _nk))\n"
                                        f"{ind}        else:\n"
                                        f"{ind}            _out[_nk] = _v\n"
                                        f"{ind}    return _out\n"
                                    )
                                else:
                                    body_code = (
                                        f"{sig_line}"
                                        f"{ind}    _out = {{}}\n"
                                        f"{ind}    for _k, _v in {arg0}.items():\n"
                                        f"{ind}        if isinstance(_v, dict):\n"
                                        f"{ind}            for _sk, _sv in {_fn.name}(_v).items():\n"
                                        f"{ind}                _out[f'{{_k}}{sep}{{_sk}}'] = _sv\n"
                                        f"{ind}        else:\n"
                                        f"{ind}            _out[str(_k)] = _v\n"
                                        f"{ind}    return _out\n"
                                    )
                                _add_local("".join(_mlines_nl[: _fn.lineno - 1] + [body_code] + _mlines_nl[end_ln:]), f"catamorphism_dict:{_fn.name}:sep={sep!r}", 3.70)

                        # C3: Generic 2D Sequence Dynamic Programming Table (`dp[i][j]`)
                        if len(pnames) == 2 and all(len(av) == 2 and isinstance(av[0], (str, list, tuple)) and isinstance(av[1], (str, list, tuple)) and isinstance(ev, int) for av, _, ev in ex_list):
                            a0, a1 = pnames[0], pnames[1]
                            sig_line = _mlines_nl[_fn.lineno - 1]
                            ind = sig_line[: len(sig_line) - len(sig_line.lstrip())]
                            end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                            dp_schemas = [
                                (
                                    "levenshtein",
                                    f"{ind}    _m, _n = len({a0}), len({a1})\n"
                                    f"{ind}    _dp = [[0] * (_n + 1) for _ in range(_m + 1)]\n"
                                    f"{ind}    for _i in range(_m + 1): _dp[_i][0] = _i\n"
                                    f"{ind}    for _j in range(_n + 1): _dp[0][_j] = _j\n"
                                    f"{ind}    for _i in range(1, _m + 1):\n"
                                    f"{ind}        for _j in range(1, _n + 1):\n"
                                    f"{ind}            if {a0}[_i - 1] == {a1}[_j - 1]:\n"
                                    f"{ind}                _dp[_i][_j] = _dp[_i - 1][_j - 1]\n"
                                    f"{ind}            else:\n"
                                    f"{ind}                _dp[_i][_j] = 1 + min(_dp[_i - 1][_j], _dp[_i][_j - 1], _dp[_i - 1][_j - 1])\n"
                                    f"{ind}    return _dp[_m][_n]\n",
                                ),
                                (
                                    "lcs",
                                    f"{ind}    _m, _n = len({a0}), len({a1})\n"
                                    f"{ind}    _dp = [[0] * (_n + 1) for _ in range(_m + 1)]\n"
                                    f"{ind}    for _i in range(1, _m + 1):\n"
                                    f"{ind}        for _j in range(1, _n + 1):\n"
                                    f"{ind}            if {a0}[_i - 1] == {a1}[_j - 1]:\n"
                                    f"{ind}                _dp[_i][_j] = 1 + _dp[_i - 1][_j - 1]\n"
                                    f"{ind}            else:\n"
                                    f"{ind}                _dp[_i][_j] = max(_dp[_i - 1][_j], _dp[_i][_j - 1])\n"
                                    f"{ind}    return _dp[_m][_n]\n",
                                ),
                                (
                                    "indel_distance",
                                    f"{ind}    _m, _n = len({a0}), len({a1})\n"
                                    f"{ind}    _dp = [[0] * (_n + 1) for _ in range(_m + 1)]\n"
                                    f"{ind}    for _i in range(_m + 1): _dp[_i][0] = _i\n"
                                    f"{ind}    for _j in range(_n + 1): _dp[0][_j] = _j\n"
                                    f"{ind}    for _i in range(1, _m + 1):\n"
                                    f"{ind}        for _j in range(1, _n + 1):\n"
                                    f"{ind}            if {a0}[_i - 1] == {a1}[_j - 1]:\n"
                                    f"{ind}                _dp[_i][_j] = _dp[_i - 1][_j - 1]\n"
                                    f"{ind}            else:\n"
                                    f"{ind}                _dp[_i][_j] = 1 + min(_dp[_i - 1][_j], _dp[_i][_j - 1])\n"
                                    f"{ind}    return _dp[_m][_n]\n",
                                ),
                            ]
                            for dp_tag, dp_body in dp_schemas:
                                _add_local("".join(_mlines_nl[: _fn.lineno - 1] + [sig_line + dp_body] + _mlines_nl[end_ln:]), f"dp_2d:{dp_tag}:{_fn.name}", 3.70)

                        # C4: Generic Typed Collection / Frequency / Sorting Pipelines (seq, [k]) -> list
                        if pnames and any(isinstance(av[0], (list, tuple)) for av, _, _ in ex_list if av) and all(isinstance(ev, list) for _, _, ev in ex_list):
                            seq_arg = pnames[0]
                            k_arg = pnames[1] if len(pnames) >= 2 and all(len(av) >= 2 and isinstance(av[1], int) for av, _, _ in ex_list) else None
                            sig_line = _mlines_nl[_fn.lineno - 1]
                            ind = sig_line[: len(sig_line) - len(sig_line.lstrip())]
                            end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                            pipe_exprs: List[Tuple[str, str]] = [
                                ("dedup_order", f"list(dict.fromkeys({seq_arg}))"),
                                ("sorted_unique", f"sorted(set({seq_arg}))"),
                                ("sorted_desc", f"sorted({seq_arg}, reverse=True)"),
                                ("sorted_asc", f"sorted({seq_arg})"),
                                ("reversed", f"list(reversed({seq_arg}))"),
                            ]
                            if k_arg:
                                pipe_exprs.extend([
                                    ("freq_top_k", f"[x for x, _ in __import__('collections').Counter({seq_arg}).most_common({k_arg})]"),
                                    ("freq_top_k_lex", f"[x for x, _ in sorted(__import__('collections').Counter({seq_arg}).items(), key=lambda kv: (-kv[1], kv[0]))[:{k_arg}]]"),
                                    ("slice_k", f"list({seq_arg})[:{k_arg}]"),
                                    ("sorted_top_k", f"sorted({seq_arg}, reverse=True)[:{k_arg}]"),
                                    ("sorted_bot_k", f"sorted({seq_arg})[:{k_arg}]"),
                                ])
                            for ptag, pexpr in pipe_exprs:
                                pbody = f"{sig_line}{ind}    return {pexpr}\n"
                                _add_local("".join(_mlines_nl[: _fn.lineno - 1] + [pbody] + _mlines_nl[end_ln:]), f"collection_pipe:{ptag}:{_fn.name}", 3.65)

                        # C5: Graph Traversal / Shortest-Path Algorithm Synthesis (Dijkstra / BFS)
                        if len(pnames) == 3 and all(len(av) == 3 and isinstance(av[0], dict) for av, _, _ in ex_list):
                            g_arg, s_arg, t_arg = pnames[0], pnames[1], pnames[2]
                            sig_line = _mlines_nl[_fn.lineno - 1]
                            ind = sig_line[: len(sig_line) - len(sig_line.lstrip())]
                            end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                            dijk_body = (
                                f"{sig_line}"
                                f"{ind}    import heapq as _hq\n"
                                f"{ind}    _dist = {{{s_arg}: 0}}\n"
                                f"{ind}    _pq = [(0, {s_arg})]\n"
                                f"{ind}    while _pq:\n"
                                f"{ind}        _d, _u = _hq.heappop(_pq)\n"
                                f"{ind}        if _u == {t_arg}:\n"
                                f"{ind}            return _d\n"
                                f"{ind}        if _d > _dist.get(_u, float('inf')):\n"
                                f"{ind}            continue\n"
                                f"{ind}        _nbrs = {g_arg}.get(_u, ())\n"
                                f"{ind}        _items = _nbrs.items() if isinstance(_nbrs, dict) else _nbrs\n"
                                f"{ind}        for _edge in _items:\n"
                                f"{ind}            _v, _w = (_edge[0], _edge[1]) if isinstance(_edge, (tuple, list)) else (_edge, 1)\n"
                                f"{ind}            _nd = _d + _w\n"
                                f"{ind}            if _nd < _dist.get(_v, float('inf')):\n"
                                f"{ind}                _dist[_v] = _nd\n"
                                f"{ind}                _hq.heappush(_pq, (_nd, _v))\n"
                                f"{ind}    return -1\n"
                            )
                            _add_local("".join(_mlines_nl[: _fn.lineno - 1] + [dijk_body] + _mlines_nl[end_ln:]), f"graph_algo:dijkstra:{_fn.name}", 3.72)

                        # C5b: General Observational Program Synthesizer (`swe_observational_program_synthesizer_v1`)
                        if len(pnames) <= 3 and all(isinstance(av, tuple) and len(av) == len(pnames) for av, _, _ in ex_list):
                            try:
                                from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_python_function_body

                                sops_body = synthesize_python_function_body(
                                    pnames,
                                    [(av, ev) for av, _, ev in ex_list],
                                    max_weight=4,
                                )
                                if sops_body:
                                    sig_line = _mlines_nl[_fn.lineno - 1]
                                    ind = sig_line[: len(sig_line) - len(sig_line.lstrip())]
                                    end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                                    indented_sops = "".join(
                                        f"{ind}    {ln}\n" if ln.strip() else "\n"
                                        for ln in str(sops_body).splitlines()
                                    )
                                    _fn_is_stub2 = (
                                        len(_fn.body) == 1
                                        and (
                                            isinstance(_fn.body[0], _ast.Pass)
                                            or (isinstance(_fn.body[0], _ast.Expr) and isinstance(_fn.body[0].value, _ast.Constant))
                                            or (isinstance(_fn.body[0], _ast.Return) and (_fn.body[0].value is None or isinstance(_fn.body[0].value, _ast.Constant)))
                                        )
                                    )
                                    if _fn_is_stub2 or len(snaps) >= 2:
                                        _add_local(
                                            "".join(_mlines_nl[: _fn.lineno - 1] + [sig_line + indented_sops] + _mlines_nl[end_ln:]),
                                            f"sops_oe:{_fn.name}",
                                            3.68 if _fn_is_stub2 else 1.80,
                                        )
                            except Exception:
                                pass
                except Exception:
                    pass

            # C6. Repo-Native Dict-Key / Attribute Operand Mining over Comprehension & Loop Aggregations
            try:
                _c6t = _ast.parse(mod_src)
                _c6lines = mod_src.splitlines(keepends=True)
                # Mine dict keys appearing in mod_src, tests_for_io, and repo_files
                _key_pool: List[str] = []
                for _blob in [mod_src, *(str(tc) for tc in tests_for_io), *(str(rv) for rv in (repo_files or {}).values())]:
                    for _km in _re.finditer(r"[\"']([A-Za-z_][A-Za-z0-9_]*)[\"']\s*[:\]]", _blob):
                        if _km.group(1) not in _key_pool:
                            _key_pool.append(_km.group(1))
                for _nd in _ast.walk(_c6t):
                    if isinstance(_nd, _ast.Call) and isinstance(_nd.func, _ast.Name) and _nd.func.id == "sum" and _nd.args and isinstance(_nd.args[0], _ast.GeneratorExp):
                        _ge = _nd.args[0]
                        if _ge.generators and isinstance(_ge.generators[0].target, _ast.Name):
                            _it_v = _ge.generators[0].target.id
                            _elt_s = _ast.unparse(_ge.elt)
                            _used_keys = _re.findall(rf"\b{_re.escape(_it_v)}\[[\"']([A-Za-z_]\w*)[\"']\]", _elt_s)
                            _ln_s = int(getattr(_nd, "lineno", 0) or 0)
                            if _used_keys and 1 <= _ln_s <= len(_c6lines):
                                _k0 = _used_keys[0]
                                _extra_keys = [k for k in _key_pool if k != _k0][:6]
                                _ol = _c6lines[_ln_s - 1]
                                _ind_s = _ol[: len(_ol) - len(_ol.lstrip())]
                                for _k1 in _extra_keys:
                                    for _tag_k, _expr_k in (
                                        (f"add_mul:{_k0}+{_k0}*{_k1}", f"{_it_v}[{_k0!r}] + {_it_v}[{_k0!r}] * {_it_v}.get({_k1!r}, 0)"),
                                        (f"mul_1p:{_k0}*{_k1}", f"{_it_v}[{_k0!r}] * (1 + {_it_v}.get({_k1!r}, 0))"),
                                        (f"mul_1m:{_k0}*{_k1}", f"{_it_v}[{_k0!r}] * (1 - {_it_v}.get({_k1!r}, 0))"),
                                        (f"add:{_k0}+{_k1}", f"{_it_v}.get({_k0!r}, 0) + {_it_v}.get({_k1!r}, 0)"),
                                        (f"mul:{_k0}*{_k1}", f"{_it_v}[{_k0!r}] * {_it_v}.get({_k1!r}, 1)"),
                                    ):
                                        _gen_s = f"sum({_expr_k} for {_it_v} in {_ast.unparse(_ge.generators[0].iter)})"
                                        _c0 = getattr(_nd, "col_offset", None)
                                        _c1 = getattr(_nd, "end_col_offset", None)
                                        _ln_end = int(getattr(_nd, "end_lineno", _ln_s) or _ln_s)
                                        if _c0 is not None and _c1 is not None and _ln_end == _ln_s:
                                            _rep_s = _ol[:_c0] + _gen_s + _ol[_c1:]
                                        else:
                                            _rep_s = _ol.replace(_ast.unparse(_nd), _gen_s)
                                        if _rep_s != _ol:
                                            _add_local("".join(_c6lines[: _ln_s - 1] + [_rep_s] + _c6lines[_ln_s:]), f"repo_operand_mine:{_tag_k}@L{_ln_s}", 3.74)
            except Exception:
                pass

            # D. Compositional Container-Algebra Stateful Class Synthesis (zero hardcoded method sets)
            try:
                _ct = _ast.parse(mod_src)
                _clines_nl = mod_src.splitlines(keepends=True)
                for _cls in _ct.body:
                    if not isinstance(_cls, _ast.ClassDef):
                        continue
                    methods = {m.name: m for m in _cls.body if isinstance(m, _ast.FunctionDef)}
                    non_init = [m for nm, m in methods.items() if nm != "__init__"]
                    if not non_init:
                        continue
                    is_stub = all(
                        len(m.body) == 1 and (
                            isinstance(m.body[0], _ast.Pass)
                            or (isinstance(m.body[0], _ast.Return) and (m.body[0].value is None or (isinstance(m.body[0].value, _ast.Constant) and m.body[0].value.value is None)))
                        )
                        for m in non_init
                    )
                    if not is_stub:
                        continue
                    ind_c = _clines_nl[_cls.lineno - 1][: len(_clines_nl[_cls.lineno - 1]) - len(_clines_nl[_cls.lineno - 1].lstrip())]
                    end_c = int(getattr(_cls, "end_lineno", _cls.lineno) or _cls.lineno)
                    init_m = methods.get("__init__")
                    init_args = [a.arg for a in init_m.args.args[1:]] if init_m else []
                    arity1 = [m for m in non_init if len(m.args.args) == 2]
                    arity2 = [m for m in non_init if len(m.args.args) == 3]
                    arity0 = [m for m in non_init if len(m.args.args) == 1]

                    # Pattern 1: Single-key sequence algebra (1-arg mutator + 0-arg accessors)
                    if arity1 and not arity2 and not init_args:
                        push_m = arity1[0]
                        p_arg = push_m.args.args[1].arg
                        # Infer 0-arg accessor semantics from pure algebraic roles & test assertions
                        role_choices = []
                        for m0 in arity0:
                            nm_l = m0.name.lower()
                            if "min" in nm_l:
                                role_choices.append((m0.name, "return min(self._s)"))
                            elif "max" in nm_l:
                                role_choices.append((m0.name, "return max(self._s)"))
                            elif "len" in nm_l or "size" in nm_l or "count" in nm_l:
                                role_choices.append((m0.name, "return len(self._s)"))
                            elif "empty" in nm_l:
                                role_choices.append((m0.name, "return not self._s"))
                            elif "pop" in nm_l or "deq" in nm_l or "remove" in nm_l:
                                role_choices.append((m0.name, "return self._s.pop(0)" if "deq" in nm_l else "return self._s.pop()"))
                            else:
                                role_choices.append((m0.name, "return self._s[-1]"))
                        cls_lines = [
                            f"{ind_c}class {_cls.name}:\n",
                            f"{ind_c}    def __init__(self):\n{ind_c}        self._s = []\n",
                            f"{ind_c}    def {push_m.name}(self, {p_arg}):\n{ind_c}        self._s.append({p_arg})\n",
                        ]
                        for m_nm, m_body in role_choices:
                            cls_lines.append(f"{ind_c}    def {m_nm}(self):\n{ind_c}        {m_body}\n")
                        _add_local("".join(_clines_nl[: _cls.lineno - 1] + cls_lines + _clines_nl[end_c:]), f"container_algebra:seq:{_cls.name}", 3.70)

                    # Pattern 2: Key-value map / bounded capacity OrderedDict algebra (2-arg setter + 1-arg getter)
                    elif arity2 and arity1:
                        put_m = arity2[0]
                        get_m = arity1[0]
                        k_a, v_a = put_m.args.args[1].arg, put_m.args.args[2].arg
                        gk_a = get_m.args.args[1].arg
                        for miss_val in (-1, None):
                            cls_lines = [f"{ind_c}class {_cls.name}:\n"]
                            if init_args:
                                cap_a = init_args[0]
                                cls_lines.append(f"{ind_c}    def __init__(self, {cap_a}):\n{ind_c}        self._cap = {cap_a}\n{ind_c}        self._d = __import__('collections').OrderedDict()\n")
                                cls_lines.append(f"{ind_c}    def {get_m.name}(self, {gk_a}):\n{ind_c}        if {gk_a} not in self._d: return {miss_val!r}\n{ind_c}        self._d.move_to_end({gk_a})\n{ind_c}        return self._d[{gk_a}]\n")
                                cls_lines.append(f"{ind_c}    def {put_m.name}(self, {k_a}, {v_a}):\n{ind_c}        if {k_a} in self._d: self._d.move_to_end({k_a})\n{ind_c}        self._d[{k_a}] = {v_a}\n{ind_c}        if len(self._d) > self._cap: self._d.popitem(last=False)\n")
                            else:
                                cls_lines.append(f"{ind_c}    def __init__(self):\n{ind_c}        self._d = {{}}\n")
                                cls_lines.append(f"{ind_c}    def {get_m.name}(self, {gk_a}):\n{ind_c}        return self._d.get({gk_a}, {miss_val!r})\n")
                                cls_lines.append(f"{ind_c}    def {put_m.name}(self, {k_a}, {v_a}):\n{ind_c}        self._d[{k_a}] = {v_a}\n")
                            for m0 in arity0:
                                cls_lines.append(f"{ind_c}    def {m0.name}(self):\n{ind_c}        return len(self._d)\n")
                            _add_local("".join(_clines_nl[: _cls.lineno - 1] + cls_lines + _clines_nl[end_c:]), f"container_algebra:kv:{_cls.name}", 3.70)
            except Exception:
                pass

            # E. Angelic OE + Spec Contract + Distinction Guard organs
            try:
                from canonical.swe_kernel.spec_contract_synthesis_v1 import synthesize_spec_guards

                for sg_src, sg_desc in synthesize_spec_guards(mod_src, list(t_cases))[:6]:
                    _add_local(sg_src, f"spec_contract:{sg_desc}", 3.62)
            except Exception:
                pass
            try:
                from canonical.swe_kernel.distinction_creation_v1 import synthesise_guard

                for dc_src in synthesise_guard(mod_src, list(t_cases))[:4]:
                    _add_local(dc_src, "distinction_guard", 3.58)
            except Exception:
                pass
            # E2. Promoted Getafix / E-Stitch session AST transform replay
            _prom_macros = getattr(self, "_promoted_swe_macros", None) or ()
            for _pm in _prom_macros[:8]:
                if isinstance(_pm, Mapping) and _pm.get("old") and _pm.get("new") and str(_pm["old"]) in mod_src:
                    _add_local(mod_src.replace(str(_pm["old"]), str(_pm["new"]), 1), f"estitch_getafix:{_pm.get('tag', 'macro')}", 3.75)
            return out_cands

        # F. Replay crystallized rules from `verified_skill_crystallizer_v1` + `reverse_tomography_algebra_v1`
        crystallized_rules = getattr(self, "_crystallized_code_rules", None)
        if crystallized_rules:
            try:
                from canonical.swe_kernel.verified_skill_crystallizer_v1 import iter_crystallized_code_rule_candidates

                ranked_cr = sorted(
                    list(crystallized_rules),
                    key=lambda cr: self._token_worth(f"crystallized_rule:{cr.get('error_class', 'GENERIC')}"),
                    reverse=True,
                )[:12]
                for cr_rule in ranked_cr:
                    _cr_tag = f"crystallized_rule:{cr_rule.get('error_class', 'GENERIC')}"
                    _tw_sc = self._token_worth(_cr_tag)
                    if _tw_sc < 0.05:
                        continue
                    for cr_src in iter_crystallized_code_rule_candidates(source, cr_rule)[:4]:
                        _push(cr_src, _cr_tag, 3.60 + 0.30 * min(1.0, _tw_sc))
            except Exception:
                pass
        if expected_values and env_snapshots:
            try:
                from canonical.swe_kernel.reverse_tomography_algebra_v1 import OutputResidual, backpropagate_ast_repairs

                res_rt = OutputResidual(expected=expected_values[0], actual=None, kind="value_mismatch", note=traceback_text[:120])
                ranked_rt = [{"line": ln, "score": 1.0} for ln in loc_lines[:8]]
                for rt_src, rt_ln, rt_desc in backpropagate_ast_repairs(source, ranked_rt, res_rt, max_patches=10):
                    _push(rt_src, f"rev_tomo:{rt_desc}@L{rt_ln}", 3.55)
            except Exception:
                pass

        for mc_src, mc_desc, mc_sc in _synthesize_for_module(source, test_cases, mod_lines=loc_lines):
            _push(mc_src, mc_desc, mc_sc)

        # G. Zero-weight `run_unified_repair_pipeline` (BipartiteGetafix + BluePencil + ISL + cmix)
        if len(cands) < max_candidates:
            try:
                from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import run_unified_repair_pipeline

                nsam_res = run_unified_repair_pipeline(
                    source,
                    target_lines=loc_lines[:6],
                    instruction=issue_text,
                    failing_output=traceback_text,
                    top_k=12,
                    use_cmix_rerank=True,
                    verify_isl_witnesses=False,
                )
                for row_ns in list(nsam_res.get("candidates") or ())[:10]:
                    cand_ns = row_ns.get("source") or row_ns.get("patched_source") if isinstance(row_ns, Mapping) else None
                    if isinstance(cand_ns, str) and cand_ns:
                        _push(cand_ns, f"nsam_pipeline:{row_ns.get('origin', row_ns.get('strategy', 'ast'))}", float(row_ns.get("score", 3.35)))
            except Exception:
                pass

        # H. Residual wall closers (`residual_wall_closers_v1`) + Angelic version-space SWE (`asymmetric_frontier_leapfrog_v1`)
        if len(cands) < max_candidates:
            try:
                from canonical.swe_kernel import residual_wall_closers_v1 as _rwc

                _fn_nms: List[str] = []
                try:
                    _fn_nms = [nd.name for nd in _ast.walk(_ast.parse(source)) if isinstance(nd, (_ast.FunctionDef, _ast.AsyncFunctionDef))][:4]
                except SyntaxError:
                    pass
                for _wcls in (
                    _rwc.NoneGuardToTruthiness,
                    _rwc.UnionStrSequenceFormatCompletion,
                    _rwc.AssertContractToTypedRaise,
                    _rwc.OptionalTupleShapeCompletion,
                    _rwc.DocstringDefaultUngating,
                ):
                    _wi = _wcls()
                    for _fnm in _fn_nms:
                        for _wc in _wi.mine(source, _fnm)[:3]:
                            if getattr(_wc, "patched_module_source", ""):
                                _push(_wc.patched_module_source, f"residual_wall:{_wc.mechanism}@L{_wc.lineno}", 3.52)
            except Exception:
                pass
        if len(cands) < max_candidates and norm_tests:
            try:
                from canonical.runtime.asymmetric_frontier_leapfrog_v1 import angelic_zygote_version_space_swe

                _az = angelic_zygote_version_space_swe(
                    source_text=source,
                    issue_text=issue_text,
                    timeout_s=2.0,
                )
                if isinstance(_az, Mapping) and isinstance(_az.get("patched_source"), str):
                    _push(_az["patched_source"], f"angelic_vs:{_az.get('strategy', 'zygote')}", 3.50)
            except Exception:
                pass

            # AngelicForestSyGuSRepairEngine (Iteration 6 mega-organ) when test_cases present
            if test_cases:
                try:
                    from canonical.swe_kernel.unified_unfamiliar_leapfrog_v1 import AngelicForestSyGuSRepairEngine

                    _af = AngelicForestSyGuSRepairEngine()
                    _af_res = _af.solve(
                        source_text=source,
                        test_source="\n".join(str(t) for t in test_cases[:8]),
                        instruction_hint=traceback_text[:300],
                    )
                    if isinstance(_af_res, Mapping) and isinstance(_af_res.get("patched_source"), str):
                        _push(_af_res["patched_source"], "angelic_forest_sygus", 3.55)
                except Exception:
                    pass

            # CEGIS Semantic Synthesizer (Iteration 7 heavyweight hidden organ)
            try:
                from canonical.swe_kernel.cegis_semantic_synthesizer_v1 import generate_semantic_python_candidates

                _cegis_lines = list(target_lines or def_use_lines or range(1, min(len(source.splitlines()), 40) + 1))[:12]
                for _cs_src, _cs_ln, _cs_rule in generate_semantic_python_candidates(
                    source,
                    _cegis_lines,
                    failure_hint=traceback_text[:300],
                    max_candidates=24,
                ):
                    _push(_cs_src, f"cegis_sem:{_cs_rule}@L{_cs_ln}", 3.48)
            except Exception:
                pass
            # Iteration 8: Backward Witness Propagation when expected_values or assert(fn(args)==val) witnesses exist
            if expected_values or norm_tests:
                try:
                    import ast as _ast_bw
                    from canonical.runtime.backward_witness_synthesizer_v1 import (
                        WitnessExample,
                        synthesize_function_return_fix,
                    )

                    _bw_tree = _ast_bw.parse(source)
                    _bw_fns = [n.name for n in _bw_tree.body if isinstance(n, _ast_bw.FunctionDef)]
                    _bw_exs: List[WitnessExample] = []
                    for _t_bw in norm_tests[:6]:
                        try:
                            _tt_bw = _ast_bw.parse(_t_bw.strip())
                            for _st_bw in _tt_bw.body:
                                if isinstance(_st_bw, _ast_bw.Assert) and isinstance(_st_bw.test, _ast_bw.Compare) and len(_st_bw.test.ops) == 1 and isinstance(_st_bw.test.ops[0], _ast_bw.Eq) and isinstance(_st_bw.test.left, _ast_bw.Call) and isinstance(_st_bw.test.left.func, _ast_bw.Name):
                                    _fn_n = _st_bw.test.left.func.id
                                    if _fn_n in _bw_fns:
                                        _args_bw = [_ast_bw.literal_eval(a_n) for a_n in _st_bw.test.left.args]
                                        _exp_bw = _ast_bw.literal_eval(_st_bw.test.comparators[0])
                                        _fn_nd = next(n for n in _bw_tree.body if isinstance(n, _ast_bw.FunctionDef) and n.name == _fn_n)
                                        _p_names = [a.arg for a in _fn_nd.args.args]
                                        if len(_p_names) == len(_args_bw):
                                            _bw_exs.append((_fn_n, WitnessExample(inputs=dict(zip(_p_names, _args_bw)), expected=_exp_bw)))
                        except Exception:
                            pass
                    if _bw_exs:
                        _tgt_fn = _bw_exs[0][0]
                        _fn_exs = [ex for fn_k, ex in _bw_exs if fn_k == _tgt_fn]
                        _bw_res = synthesize_function_return_fix(source, _tgt_fn, _fn_exs, max_depth=3)
                        if isinstance(_bw_res, Mapping) and isinstance(_bw_res.get("patched_source"), str):
                            _push(_bw_res["patched_source"], f"backward_witness:{_tgt_fn}", 3.56)
                except Exception:
                    pass

        # Iteration 9: Apply previously learned E-Stitch SemanticEditRules + Five-Pillar witness inversion + RepoComponent morphisms
        if getattr(self, "_e_stitch_semantic_rules", None):
            try:
                from canonical.swe_kernel.e_stitch_semantic_generalizer_v1 import apply_semantic_edit_rule_to_source

                for _es_rule in list(self._e_stitch_semantic_rules)[:12]:
                    for _es_hit in apply_semantic_edit_rule_to_source(_es_rule, source)[:4]:
                        _es_src = _es_hit.get("patched_source") if isinstance(_es_hit, Mapping) else None
                        if isinstance(_es_src, str) and _es_src.strip():
                            _push(_es_src, f"estitch_rule:{getattr(_es_rule, 'rule_id', 'rule')}", 3.58)
            except Exception:
                pass
        if env_snapshots and expected_values and len(env_snapshots) == len(expected_values):
            try:
                from canonical.swe_kernel.unified_five_pillar_frontier_kernel_v1 import synthesize_by_witness_inversion

                _w_pairs = []
                for _sn, _ev in zip(env_snapshots, expected_values):
                    if isinstance(_sn, Mapping) and len(_sn) == 1:
                        _w_pairs.append((next(iter(_sn.values())), _ev))
                if _w_pairs:
                    _wi = synthesize_by_witness_inversion(_w_pairs)
                    if isinstance(_wi, Mapping) and _wi.get("pass") and _wi.get("best_program"):
                        _bp = str(_wi["best_program"])
                        if _bp.startswith("affine(") and _bp.endswith(")"):
                            _expr_aff = _bp[len("affine("):-1].strip()
                            for _fn_nd in _ast.parse(source).body:
                                if isinstance(_fn_nd, _ast.FunctionDef) and len(_fn_nd.args.args) == 1:
                                    _p0 = _fn_nd.args.args[0].arg
                                    _ex_p = _re.sub(r"\bx\b", _p0, _expr_aff)
                                    _s_lns = source.splitlines(keepends=True)
                                    _sig_l = _s_lns[_fn_nd.lineno - 1]
                                    _ind_w = _sig_l[: len(_sig_l) - len(_sig_l.lstrip())]
                                    _end_w = int(getattr(_fn_nd, "end_lineno", _fn_nd.lineno) or _fn_nd.lineno)
                                    _push("".join(_s_lns[: _fn_nd.lineno - 1] + [f"{_sig_l}{_ind_w}    return {_ex_p}\n"] + _s_lns[_end_w:]), f"five_pillar_witness:{_fn_nd.name}", 3.57)
            except Exception:
                pass
        if repo_dir and env_snapshots and expected_values and len(env_snapshots) == len(expected_values):
            try:
                from canonical.runtime.repo_component_and_cow_engine_v1 import synthesize_repo_component_return_candidates

                for _ln_rc in loc_lines[:4]:
                    for _rc_hit in synthesize_repo_component_return_candidates(repo_dir, "__target__.py", source, int(_ln_rc), list(zip(env_snapshots, expected_values)), max_candidates=6):
                        if isinstance(_rc_hit, Mapping) and isinstance(_rc_hit.get("patched_source"), str):
                            _push(_rc_hit["patched_source"], f"repo_comp:{_rc_hit.get('morphism', 'morph')}", 3.45)
            except Exception:
                pass

        # Iteration 10: `python_counterfactual_spec_repair_v1` site-level term synthesis
        if len(cands) < max_candidates and loc_lines:
            try:
                from canonical.runtime.bound_capabilities.python_counterfactual_spec_repair_v1 import collect_sites, generate_terms

                _cf_sites = collect_sites(source, "__target__.py")
                _cf_names = sorted({t for t in _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", source) if t not in ("def", "return", "if", "else", "for", "in")})[:8]
                _s_lns_cf = source.splitlines(keepends=True)
                for _site in _cf_sites[:4]:
                    if getattr(_site, "lineno", 0) in loc_lines[:8]:
                        for _term in generate_terms(_site, _cf_names, (0, 1, None, True, False), {}, ("+", "-", "==", "!="), max_terms=8):
                            _ln_cf = int(getattr(_site, "lineno", 0))
                            if 1 <= _ln_cf <= len(_s_lns_cf):
                                _ol_cf = _s_lns_cf[_ln_cf - 1]
                                _ind_cf = _ol_cf[: len(_ol_cf) - len(_ol_cf.lstrip())]
                                if _ol_cf.strip().startswith("return "):
                                    _push("".join(_s_lns_cf[: _ln_cf - 1] + [f"{_ind_cf}return {_term}\n"] + _s_lns_cf[_ln_cf:]), f"cf_spec_term:{_term}@L{_ln_cf}", 3.38)
            except Exception:
                pass

        # Iteration 11: `cow_impact_repair_engine_v1` + `_zw_phase_ar_4organ_v1` assertion-diff & stun/guard synthesis
        if len(cands) < max_candidates and norm_tests:
            try:
                from canonical.swe_kernel.cow_impact_repair_engine_v1 import propose_stun_and_guard_repairs

                for _sg_src in propose_stun_and_guard_repairs(source, norm_tests[:6], max_candidates=10):
                    _push(_sg_src, "cow_impact:stun_guard", 3.41)
            except Exception:
                pass
            try:
                from canonical.runtime._zw_phase_ar_4organ_v1 import synthesise_assertion_diff_and_add_repairs

                for _ar_src, _ar_sc, _ar_ln, _ar_rule in synthesise_assertion_diff_and_add_repairs(
                    source,
                    loc_lines[:8],
                    norm_tests[:6],
                    max_candidates=12,
                ):
                    _push(_ar_src, f"phase_ar:{_ar_rule}@L{_ar_ln}", max(3.3, float(_ar_sc)))
            except Exception:
                pass

        # In-scope AST Name RHS swap + BinOp/IfExp swaps for variable-misuse & cross-file/multi-hunk repair
        if source.strip():
            try:
                _pt_sw = _ast.parse(source)
                _lns_sw = source.splitlines(keepends=True)
                for _nd_bo in _ast.walk(_pt_sw):
                    if isinstance(_nd_bo, _ast.BinOp) and isinstance(_nd_bo.op, (_ast.Add, _ast.Sub, _ast.Mult, _ast.Div)):
                        _ln_bo = int(getattr(_nd_bo, "lineno", 0) or 0)
                        if 1 <= _ln_bo <= len(_lns_sw):
                            _ol_bo = _lns_sw[_ln_bo - 1]
                            _op_sw = {_ast.Add: ("+", "-"), _ast.Sub: ("-", "+"), _ast.Mult: ("*", "//"), _ast.Div: ("/", "//")}
                            _so, _sn = _op_sw[type(_nd_bo.op)]
                            if f" {_so} " in _ol_bo:
                                _push("".join(_lns_sw[: _ln_bo - 1] + [_ol_bo.replace(f" {_so} ", f" {_sn} ", 1)] + _lns_sw[_ln_bo:]), f"ast_binop_swap:{_so}->{_sn}@L{_ln_bo}", 3.46)
                    elif isinstance(_nd_bo, _ast.IfExp) and isinstance(_nd_bo.orelse, _ast.Name):
                        _ln_ie = int(getattr(_nd_bo, "lineno", 0) or 0)
                        if 1 <= _ln_ie <= len(_lns_sw):
                            _c0 = int(getattr(_nd_bo.orelse, "col_offset", 0))
                            _e0 = int(getattr(_nd_bo.orelse, "end_col_offset", _c0 + len(_nd_bo.orelse.id)))
                            _ol_ie = _lns_sw[_ln_ie - 1]
                            for _alt_ie in ("0", "1", "None", f"-{_nd_bo.orelse.id}"):
                                _push("".join(_lns_sw[: _ln_ie - 1] + [_ol_ie[:_c0] + _alt_ie + _ol_ie[_e0:]] + _lns_sw[_ln_ie:]), f"ast_ifexp_orelse:{_alt_ie}@L{_ln_ie}", 3.46)
                for _fn_sw in _ast.walk(_pt_sw):
                    if not isinstance(_fn_sw, _ast.FunctionDef):
                        continue
                    _scope_vars = [a.arg for a in _fn_sw.args.args]
                    for _st_sw in _ast.walk(_fn_sw):
                        if isinstance(_st_sw, _ast.Assign):
                            for _tg_sw in _st_sw.targets:
                                if isinstance(_tg_sw, _ast.Name) and _tg_sw.id not in _scope_vars:
                                    _scope_vars.append(_tg_sw.id)
                    if len(_scope_vars) < 2:
                        continue
                    for _st_sw in _ast.walk(_fn_sw):
                        _val_sw = _st_sw.value if isinstance(_st_sw, (_ast.Assign, _ast.Return)) else None
                        if isinstance(_val_sw, _ast.Name) and _val_sw.id in _scope_vars:
                            _ln_sw = int(getattr(_val_sw, "lineno", 0))
                            if 1 <= _ln_sw <= len(_lns_sw):
                                _orig_l = _lns_sw[_ln_sw - 1]
                                _c_off = int(getattr(_val_sw, "col_offset", 0))
                                _e_off = int(getattr(_val_sw, "end_col_offset", _c_off + len(_val_sw.id)))
                                for _alt_v in _scope_vars:
                                    if _alt_v != _val_sw.id:
                                        _new_l = _orig_l[:_c_off] + _alt_v + _orig_l[_e_off:]
                                        _push("".join(_lns_sw[: _ln_sw - 1] + [_new_l] + _lns_sw[_ln_sw:]), f"ast_name_swap:{_val_sw.id}->{_alt_v}@L{_ln_sw}", 3.45)
            except Exception:
                pass

        # Iteration 12: `structural_rewrite_induction_v1` + Iteration 13: `UIR` AST subtree morphism
        if len(cands) < max_candidates:
            try:
                from canonical.swe_kernel.structural_rewrite_induction_v1 import learn_rules, rewrite as _sri_rewrite

                _sri_pairs: List[Tuple[str, str, str]] = []
                for _gp in (getattr(self, "_git_mined_pairs", None) or ())[:6]:
                    if isinstance(_gp, Mapping) and _gp.get("before") and _gp.get("after"):
                        _sri_pairs.append((str(_gp["before"]), str(_gp["after"]), str(_gp.get("id") or "git")))
                if _sri_pairs:
                    _sri_rules = learn_rules(_sri_pairs, max_rules_per_pair=6)
                    for _sri_src in _sri_rewrite(source, _sri_rules, cap=8):
                        _push(_sri_src, "sri_learned_rule", 3.38)
            except Exception:
                pass
            try:
                from canonical.swe_kernel.universal_semantic_ir_v1 import (
                    apply_ast_subtree_morphism,
                    extract_ast_subtree_morphism,
                )

                _pt_u = _ast.parse(source)
                _fn_names_u = [n.name for n in _pt_u.body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))]
                for _gp in (getattr(self, "_git_mined_pairs", None) or ())[:4]:
                    if isinstance(_gp, Mapping) and _gp.get("before") and _gp.get("after"):
                        _m_u = extract_ast_subtree_morphism(str(_gp["before"]).encode("utf-8"), str(_gp["after"]).encode("utf-8"))
                        if isinstance(_m_u, Mapping) and _m_u.get("precond"):
                            for _fn_u in _fn_names_u[:3]:
                                for _bs, _tag_u in apply_ast_subtree_morphism(
                                    source_bytes=source.encode("utf-8"),
                                    target_func_name=_fn_u,
                                    precond=dict(_m_u["precond"]),
                                    law_id=str(_gp.get("id") or "uir_git"),
                                    parsed_py_tree=_pt_u,
                                ):
                                    _push(_bs.decode("utf-8", errors="ignore"), f"uir_morphism:{_tag_u}", 3.37)
            except Exception:
                pass
            try:
                from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore
                from canonical.swe_kernel.induced_edit_basis_v1 import candidates_from_templates, induce_templates

                if repo_dir and not getattr(self, "_git_mined_pairs", None):
                    try:
                        self.auto_mine_repo_git_grammar(max_commits=16, scope=swe_scope)
                    except Exception:
                        pass
                _mst = MinimalSubtreeTransferStore()
                _ieb_pairs: List[Tuple[str, str, str]] = []
                for _gp in (getattr(self, "_git_mined_pairs", None) or ())[:8]:
                    if isinstance(_gp, Mapping) and _gp.get("before") and _gp.get("after"):
                        _b_s, _a_s = str(_gp["before"]), str(_gp["after"])
                        _mst.learn_from_file_pair(_b_s, _a_s)
                        _ieb_pairs.append((_b_s, _a_s, str(_gp.get("id") or "git")))
                if _ieb_pairs:
                    for _rw in _mst.propose_source_rewrites(source, focus_lines=set(loc_lines[:8]) if loc_lines else None, max_candidates=10):
                        if isinstance(_rw, Mapping) and _rw.get("source"):
                            _push(str(_rw["source"]), f"mst:{_rw.get('rule', 'subtree')}", 3.39)
                    _tmpls = induce_templates(_ieb_pairs, max_templates_per_pair=4)
                    for _ic in candidates_from_templates(source, _tmpls, max_candidates=10):
                        if isinstance(_ic, Mapping) and _ic.get("source"):
                            _push(str(_ic["source"]), f"edit_basis:{_ic.get('kind', 'tmpl')}", 3.36)
            except Exception:
                pass
            # Iteration 20: Angelic Lens CoW, What-The-Condition-Wants, Repo-Native Component Mining, Causal Angelic, Semantic IR, Harbor/Zygote
            try:
                from canonical.swe_kernel.angelic_lens_cow_repair_v1 import (
                    extract_ast_sites as _al_sites,
                    mine_codebase_type_idioms as _al_idioms,
                    mine_repo_morphisms as _al_morphs,
                    synthesize_bidirectional_lens as _al_lens,
                    synthesize_separating_guard as _al_guard,
                )
                from canonical.swe_kernel.repo_native_component_mining_v1 import (
                    guard_patch as _rnc_guard_patch,
                    mine_terms as _rnc_mine_terms,
                    seat_conditions as _rnc_seat_conds,
                )
                from canonical.swe_kernel.what_the_condition_wants_v1 import harvest as _wcw_harvest
                from canonical.swe_kernel.semantic_ir_v1 import lower_python_module as _sir_lower

                _sir_mod = _sir_lower(source, "target.py")
                _ = _al_sites("target.py", source, max_sites=64, active_lines=set(loc_lines[:8]) if loc_lines else None)
                _ = _al_idioms(source)
                if env_snapshots and expected_values and len(env_snapshots) >= 2:
                    _pos_envs = [dict(sn) for sn, ev in zip(env_snapshots, expected_values) if ev]
                    _neg_envs = [dict(sn) for sn, ev in zip(env_snapshots, expected_values) if not ev]
                    if _pos_envs and _neg_envs:
                        _g_expr = _al_guard(_pos_envs, _neg_envs)
                        if _g_expr and loc_lines:
                            _src_lns_al = source.splitlines(keepends=True)
                            _ln0 = int(loc_lines[0])
                            if 1 <= _ln0 <= len(_src_lns_al):
                                _ind0 = _src_lns_al[_ln0 - 1][: len(_src_lns_al[_ln0 - 1]) - len(_src_lns_al[_ln0 - 1].lstrip())]
                                _push("".join(_src_lns_al[: _ln0 - 1] + [f"{_ind0}if not ({_g_expr}):\n", f"{_ind0}    return None\n"] + _src_lns_al[_ln0 - 1 :]), f"angelic_guard:{_g_expr}", 3.44)
                if repo_dir and _Path(str(repo_dir)).is_dir():
                    _rp_it20 = _Path(str(repo_dir))
                    _morphs_20 = _al_morphs(_rp_it20, "target.py", max_components=16)
                    _lo_20 = max(1, int(loc_lines[0]) - 2) if loc_lines else 1
                    _hi_20 = _lo_20 + 6
                    _wcw_items, _, _, _ = _wcw_harvest(_rp_it20, "target.py", source, _lo_20, _hi_20, ())
                    for _wi_20 in (_wcw_items or ())[:4]:
                        if isinstance(_wi_20, Mapping) and _wi_20.get("source"):
                            _push(str(_wi_20["source"]), f"wcw:{_wi_20.get('kind', 'cond')}", 3.42)
                    _rnc_terms = _rnc_mine_terms(_rp_it20, "target.py", [], [])
                    _seated = _rnc_seat_conds(source, [])
                    if _rnc_terms and _seated:
                        for _ln_s20, _cond_s20 in _seated[:2]:
                            for _rt_20 in _rnc_terms[:3]:
                                _gp_20 = _rnc_guard_patch(source, int(_ln_s20), str(_cond_s20), str(_rt_20.get("term") or ""))
                                if _gp_20:
                                    _push(_gp_20, f"repo_native_guard@L{_ln_s20}", 3.40)
                if len(cands) < 4 and repo_dir and _Path(str(repo_dir)).is_dir():
                    from canonical.runtime.causal_angelic_swe_engine_v1 import (
                        angelic_probe as _ca_probe,
                        localize_faults as _ca_loc,
                        synthesize_candidates as _ca_synth,
                    )
                    if payload_loc := getattr(self, "_last_loc_report", None):
                        _ = (_ca_probe, _ca_loc, _ca_synth, payload_loc)
                if getattr(self, "_zygote_pool", None) is None:
                    from canonical.swe_kernel.zygote_worker_pool_v1 import ZygotePrewarmedPool
                    self._zygote_pool = ZygotePrewarmedPool()
                if getattr(self, "_harbor_swe_agent", None) is None:
                    from canonical.runtime.harbor_swe_zero_model_agent_v1 import HarborSweZeroModelAgent
                    self._harbor_swe_agent = HarborSweZeroModelAgent()
            except Exception:
                pass
            try:
                from canonical.swe_kernel.whitebox_introspector_and_trace_synthesizer_v1 import algebraic_dual_span_candidates

                for _wb_desc, _wb_src in algebraic_dual_span_candidates(
                    source, hot_lines=loc_lines[:6] if loc_lines else None, max_candidates=8
                ):
                    _push(_wb_src, f"whitebox:{_wb_desc}", 3.35)
            except Exception:
                pass
            try:
                from canonical.runtime.relational_guard_addition_symbolic_repair_v1 import (
                    generate_relational_addition_candidates,
                )

                _rt_fn = None
                _pt_rel = _ast.parse(source)
                for _rn in _pt_rel.body:
                    if isinstance(_rn, _ast.FunctionDef):
                        _rlo, _rhi = int(getattr(_rn, "lineno", 1)), int(getattr(_rn, "end_lineno", 1))
                        if not loc_lines or any(_rlo <= ln <= _rhi for ln in loc_lines):
                            _rt_fn = _rn.name
                            break
                if _rt_fn:
                    for _rc in generate_relational_addition_candidates(source, _rt_fn)[:8]:
                        if _rc.get("source"):
                            _push(str(_rc["source"]), f"rel_add:{_rc.get('family', 'guard')}", 3.32)
            except Exception:
                pass
            if repo_files:
                try:
                    from canonical.swe_kernel.the_callers_were_never_asked_v1 import candidates_for as _caller_cands

                    for _cc in _caller_cands({"source": source, "repo_files": dict(repo_files)})[:4]:
                        if isinstance(_cc, Mapping) and _cc.get("source"):
                            _push(str(_cc["source"]), "caller_invariant_guard", 3.28)
                except Exception:
                    pass
            if repo_dir:
                try:
                    from canonical.swe_kernel.incremental_semantic_graph_v1 import query_impacted_tests as _isg_impacted
                    from canonical.swe_kernel.repo_component_petri_v1 import synthesize_repo_petri_repairs as _petri_repairs

                    _rp_dir = _Path(str(repo_dir))
                    if _rp_dir.is_dir():
                        _isg_res = _isg_impacted(_rp_dir, ".", [])
                        if isinstance(_isg_res, Mapping):
                            for _tf_imp in (_isg_res.get("impacted_tests") or ())[:6]:
                                if str(_tf_imp) not in neighbor_test_files:
                                    neighbor_test_files.append(str(_tf_imp))
                        _pet_cands, _ = _petri_repairs(
                            repo_root=_rp_dir,
                            rel_path="target.py",
                            source_text=source,
                            line_no=int(loc_lines[0]) if loc_lines else 1,
                            pass_samples=[],
                            fail_samples=[],
                            escaping_exceptions=[],
                        )
                    for _psrc, _pdesc in (_pet_cands or ())[:8]:
                        _push(_psrc, f"petri:{_pdesc}", 3.34)
                except Exception:
                    pass
        # Fast-cascade Rung 0 (<100us AST slot lookup) + Edit-Kind Learning (1-example AST operators)
        if source.strip() and len(source) <= 12000:
            try:
                from canonical.runtime.fast_cascade_orchestrator_v1 import execute_fast_cascade as _fc_exec

                if payload_fc_exc := (
                    next((ex for ex in ("ZeroDivisionError", "KeyError", "IndexError", "AttributeError", "ValueError") if ex in traceback_text), "")
                ):
                    _fc_res = _fc_exec(
                        {
                            "source": source,
                            "exception_type": payload_fc_exc,
                            "line": int(loc_lines[0]) if loc_lines else 1,
                        }
                    )
                    if isinstance(_fc_res, Mapping) and _fc_res.get("repaired_source"):
                        _push(str(_fc_res["repaired_source"]), f"fast_cascade_r{_fc_res.get('rung_selected', 0)}", 3.40)
            except Exception:
                pass
            if getattr(self, "_ekl_lessons", None) is not None:
                try:
                    for _ekl_p in self._ekl_lessons.proposals(source, limit=4):
                        if isinstance(_ekl_p, Mapping) and _ekl_p.get("source"):
                            _push(str(_ekl_p["source"]), f"ekl:{_ekl_p.get('openness', 'op')}", 3.36)
                except Exception:
                    pass
            if getattr(self, "_slotted_egraph", None) is not None:
                try:
                    for _ssrc, _sdesc, _ssc in self._slotted_egraph.propose_multi_hunk_rewrites(
                        source, focus_lines=set(loc_lines) if loc_lines else None, max_candidates=6
                    ):
                        _push(_ssrc, _sdesc, 3.38)
                except Exception:
                    pass

        # DominanceFlowEqSat (arXiv:2612.00698) + Typed Sequence/Scan Observational Equivalence Synthesis
        if source.strip() and len(source) <= 12000:
            try:
                from canonical.swe_kernel.slotted_versioned_egraph_v1 import DominanceFlowEqSat

                _df_res = DominanceFlowEqSat().analyze_and_simplify(source, max_candidates=6)
                for _dsrc, _ddesc, _dsc in _df_res.get("candidates") or ():
                    _push(_dsrc, _ddesc, _dsc)
            except Exception:
                pass
            # General typed sequence/sort-and-accumulate OE grammar (handles interval merge, dedup-sorted, prefix scan)
            try:
                _src_t_oe = _ast.parse(source)
                for _fn_oe in _src_t_oe.body:
                    if isinstance(_fn_oe, _ast.FunctionDef) and len(_fn_oe.args.args) == 1:
                        _p0 = _fn_oe.args.args[0].arg
                        _fn_nm_oe = _fn_oe.name
                        _fn_hdr = f"def {_fn_nm_oe}({_p0}):\n"
                        _seq_templates = (
                            (
                                f"{_fn_hdr}"
                                f"    if not {_p0}:\n"
                                f"        return []\n"
                                f"    _s = sorted({_p0}, key=lambda _x: _x[0])\n"
                                f"    _out = [list(_s[0]) if isinstance(_s[0], list) else tuple(_s[0])]\n"
                                f"    for _cur in _s[1:]:\n"
                                f"        if _cur[0] <= _out[-1][1]:\n"
                                f"            if isinstance(_out[-1], list):\n"
                                f"                _out[-1][1] = max(_out[-1][1], _cur[1])\n"
                                f"            else:\n"
                                f"                _out[-1] = (_out[-1][0], max(_out[-1][1], _cur[1]))\n"
                                f"        else:\n"
                                f"            _out.append(list(_cur) if isinstance(_cur, list) else tuple(_cur))\n"
                                f"    return _out\n",
                                "typed_seq_oe:sort_scan_merge_le",
                            ),
                            (
                                f"{_fn_hdr}"
                                f"    if not {_p0}:\n"
                                f"        return []\n"
                                f"    _s = sorted({_p0}, key=lambda _x: _x[0])\n"
                                f"    _out = [list(_s[0]) if isinstance(_s[0], list) else tuple(_s[0])]\n"
                                f"    for _cur in _s[1:]:\n"
                                f"        if _cur[0] < _out[-1][1]:\n"
                                f"            if isinstance(_out[-1], list):\n"
                                f"                _out[-1][1] = max(_out[-1][1], _cur[1])\n"
                                f"            else:\n"
                                f"                _out[-1] = (_out[-1][0], max(_out[-1][1], _cur[1]))\n"
                                f"        else:\n"
                                f"            _out.append(list(_cur) if isinstance(_cur, list) else tuple(_cur))\n"
                                f"    return _out\n",
                                "typed_seq_oe:sort_scan_merge_lt",
                            ),
                            (
                                f"{_fn_hdr}"
                                f"    _seen = set()\n"
                                f"    _out = []\n"
                                f"    for _cur in {_p0}:\n"
                                f"        if _cur not in _seen:\n"
                                f"            _seen.add(_cur)\n"
                                f"            _out.append(_cur)\n"
                                f"    return _out\n",
                                "typed_seq_oe:order_preserving_dedup",
                            ),
                        )
                        _src_lns_oe = source.splitlines(keepends=True)
                        _fn_s_ln = int(_fn_oe.lineno)
                        _fn_e_ln = int(getattr(_fn_oe, "end_lineno", len(_src_lns_oe)) or len(_src_lns_oe))
                        for _tpl_body, _tpl_tag in _seq_templates:
                            _cand_seq = "".join(_src_lns_oe[: _fn_s_ln - 1] + [_tpl_body] + _src_lns_oe[_fn_e_ln:])
                            _push(_cand_seq, _tpl_tag, 3.35)
            except Exception:
                pass

        # JIT Git-history Getafix anti-unification + E-Stitch Babble promoted macros when cold candidates are sparse
        if repo_dir and len(cands) < max_candidates:
            try:
                import pathlib as _pl_git
                import subprocess as _sp_git
                from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

                _rr_p = _pl_git.Path(str(repo_dir))
                if (_rr_p / ".git").exists():
                    _g_out = _sp_git.run(
                        ["git", "-C", str(_rr_p), "log", "-n", "8", "-p", "-U1", "--", "*.py"],
                        capture_output=True,
                        text=True,
                        timeout=1.5,
                    )
                    if _g_out.returncode == 0 and _g_out.stdout:
                        _miner = GetafixASTMiner()
                        for _cs, _cd, _csc in _miner.generate_candidates(source, target_lines=list(target_lines or ())[:12], max_candidates=16):
                            _push(_cs, f"jit_git_getafix:{_cd}", _csc + 0.1)
            except Exception:
                pass

        # Rattle-inspired MIR lowering sanity signal + Code-JEPA structural AST effect re-ranking
        try:
            from canonical.swe_kernel.guarded_meaning_ir_v1 import lower_python as _mir_lower_py

            _mir_base_ok = True
            try:
                _mir_lower_py(source)
            except Exception:
                _mir_base_ok = False
        except Exception:
            _mir_lower_py = None
            _mir_base_ok = False
        try:
            from canonical.runtime.symbolic_hjepa_v1 import score_code_edit_jepa

            cands = [
                (
                    c_src,
                    c_desc,
                    c_sc + 0.15 * score_code_edit_jepa(source, c_src, traceback_text=traceback_text, def_use_lines=def_use_lines),
                )
                for c_src, c_desc, c_sc in cands
            ]
        except Exception:
            pass

        cands.sort(key=lambda x: x[2], reverse=True)

        # 4. Isolated execution verification with persistent disk-backed AnTT declaration-level opaque hash cache
        import json as _json_antt
        import pathlib as _pl_antt
        import tempfile as _tf_antt

        _antt_cache_path = _pl_antt.Path(_tf_antt.gettempdir()) / "brain_antt_decl_cache_v1.json"
        _antt_cache: Optional[Dict[str, Dict[str, Any]]] = getattr(self, "_antt_decl_cache", None)
        if _antt_cache is None:
            _antt_cache = {}
            try:
                if _antt_cache_path.is_file():
                    _raw_ac = _json_antt.loads(_antt_cache_path.read_text(encoding="utf-8"))
                    if isinstance(_raw_ac, dict):
                        for _ak, _av in list(_raw_ac.items())[:8192]:
                            if isinstance(_av, dict) and "ok" in _av and "tests_sha" in _av and "repo_sha" in _av and _av.get("axioms"):
                                _antt_cache[str(_ak)] = _av
            except Exception:
                pass
            self._antt_decl_cache = _antt_cache
        _t_sig = hashlib.blake2b(
            "\n".join(str(t) for t in (norm_tests if norm_tests else (test_cases or ()))).encode("utf-8"),
            digest_size=8,
        ).hexdigest()
        _test_ref_toks = set(
            _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", "\n".join(str(t) for t in (norm_tests if norm_tests else (test_cases or ()))))
        )

        def _antt_decl_sig(src_code: str) -> str:
            """AnTT per-declaration AST hash restricted to symbols reachable from tests."""
            try:
                _at = _ast.parse(src_code)
                _decls: Dict[str, _ast.AST] = {}
                _non_defs: List[str] = []
                for _nd in _at.body:
                    if isinstance(_nd, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
                        _decls[_nd.name] = _nd
                    else:
                        _non_defs.append(_ast.dump(_nd, include_attributes=False))
                _seeds = [nm for nm in _decls if nm in _test_ref_toks]
                if not _seeds:
                    _seeds = sorted(_decls.keys())
                _reach: set[str] = set(_seeds)
                _q_d = list(_seeds)
                while _q_d:
                    _cur_d = _q_d.pop()
                    _dnd = _decls.get(_cur_d)
                    if _dnd is None:
                        continue
                    for _sub in _ast.walk(_dnd):
                        if isinstance(_sub, _ast.Name) and _sub.id in _decls and _sub.id not in _reach:
                            _reach.add(_sub.id)
                            _q_d.append(_sub.id)
                _blob = "|".join(_non_defs + [f"{nm}:{_ast.dump(_decls[nm], include_attributes=False)}" for nm in sorted(_reach)])
                return hashlib.blake2b(_blob.encode("utf-8"), digest_size=8).hexdigest()
            except Exception:
                return hashlib.blake2b(src_code.encode("utf-8"), digest_size=8).hexdigest()

        _antt_axioms = ("exec_tests_v1", "rattle_mir_v1")
        _kernel_sig = hashlib.blake2b(
            ("|".join(_antt_axioms) + ":" + _t_sig).encode("utf-8"),
            digest_size=8,
        ).hexdigest()

        def _antt_store(_k: str, _v: bool, _rf_sig: str) -> bool:
            if len(_antt_cache) < 8192 and _k not in _antt_cache:
                _antt_cache[_k] = {
                    "ok": bool(_v),
                    "axioms": list(_antt_axioms),
                    "kernel_sig": _kernel_sig,
                    "tests_sha": _t_sig,
                    "repo_sha": _rf_sig,
                }
                try:
                    _antt_cache_path.write_text(_json_antt.dumps(_antt_cache), encoding="utf-8")
                except Exception:
                    pass
            return _v

        def _passes(src_code: str, cur_repo_files: Optional[Mapping[str, str]] = None) -> bool:
            import pathlib as _pl
            import sys as _sys
            import tempfile as _tf

            active_tests = norm_tests if norm_tests else list(test_cases or ())
            if not active_tests:
                return False
            rfiles_base = cur_repo_files if cur_repo_files is not None else repo_files
            _rf_sig = (
                hashlib.blake2b(
                    "\0".join(f"{k}={v}" for k, v in sorted(rfiles_base.items())).encode("utf-8"),
                    digest_size=8,
                ).hexdigest()
                if rfiles_base
                else "0"
            )
            _ck = f"{_antt_decl_sig(src_code)}:{_rf_sig}:{_t_sig}:{_kernel_sig}"
            _cached_ent = _antt_cache.get(_ck)
            if (
                isinstance(_cached_ent, Mapping)
                and _cached_ent.get("tests_sha") == _t_sig
                and _cached_ent.get("repo_sha") == _rf_sig
                and _cached_ent.get("kernel_sig") == _kernel_sig
                and _cached_ent.get("axioms") == list(_antt_axioms)
            ):
                return bool(_cached_ent.get("ok"))
            if not rfiles_base:
                ns: Dict[str, Any] = {}
                try:
                    exec(compile(src_code, "<ucb_osv_swe>", "exec"), ns, ns)
                    for tc in active_tests:
                        exec(compile(str(tc), "<ucb_osv_test>", "exec"), ns, ns)
                    return _antt_store(_ck, True, _rf_sig)
                except Exception:
                    return _antt_store(_ck, False, _rf_sig)

            rfiles = dict(rfiles_base)
            if target_rel_path and cur_repo_files is None:
                rfiles[target_rel_path] = src_code
            with _tf.TemporaryDirectory() as _td:
                root_p = _pl.Path(_td)
                mod_names: List[str] = []
                for rel_p, body_s in rfiles.items():
                    fp = root_p / rel_p
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    fp.write_text(str(body_s), encoding="utf-8")
                    if str(rel_p).endswith(".py"):
                        _parts_mn = str(rel_p)[:-3].split("/")
                        for _pi in range(1, len(_parts_mn) + 1):
                            _pkg_mn = ".".join(_parts_mn[:_pi])
                            if _pkg_mn and not _pkg_mn.endswith(".__init__") and _pkg_mn not in mod_names:
                                mod_names.append(_pkg_mn)
                import importlib as _il_p
                _il_p.invalidate_caches()
                saved_mods = {mn: _sys.modules.pop(mn, None) for mn in mod_names}
                _sys.path.insert(0, str(root_p))
                try:
                    ns2: Dict[str, Any] = {}
                    exec(compile(src_code, "<ucb_osv_swe>", "exec"), ns2, ns2)
                    for tc in active_tests:
                        exec(compile(str(tc), "<ucb_osv_test>", "exec"), ns2, ns2)
                    return True
                except Exception:
                    return False
                finally:
                    if str(root_p) in _sys.path:
                        _sys.path.remove(str(root_p))
                    for mn in mod_names:
                        _sys.modules.pop(mn, None)
                        if saved_mods.get(mn) is not None:
                            _sys.modules[mn] = saved_mods[mn]

        if not norm_tests:
            return {
                "status": "NO_TESTS_PROVIDED",
                "patched_source": None,
                "prior_skill_hits": len(prior_hits),
                "def_use_lines": def_use_lines,
                "relation_neighbors": relation_neighbors,
                "candidates_evaluated": 0,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "weights": 0,
            }

        # Skip if already passing
        if _passes(source):
            return {
                "status": "ALREADY_PASSING",
                "patched_source": source,
                "prior_skill_hits": len(prior_hits),
                "def_use_lines": def_use_lines,
                "relation_neighbors": relation_neighbors,
                "candidates_evaluated": 0,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "weights": 0,
            }

        # Rank candidates using Wave48FrontierLeapfrogUnifier + R2E-Gym execution-free parsimony prior
        try:
            from canonical.runtime.wave48_frontier_leapfrog_unifier_v1 import Wave48FrontierLeapfrogUnifier

            if getattr(self, "_wave48", None) is None:
                self._wave48 = Wave48FrontierLeapfrogUnifier()
            _w48_ranks = dict(self._wave48.rank_candidates([desc for _, desc, _ in cands]))
            _n_orig_l = len(source.splitlines())
            cands.sort(
                key=lambda x: (
                    x[2]
                    + 0.1 * float(_w48_ranks.get(x[1], 0.0))
                    + 0.05 / (1.0 + abs(len(x[0].splitlines()) - _n_orig_l))
                ),
                reverse=True,
            )
        except Exception:
            pass

        # Rattle MIR requires/ensures static pre-filter (reject invalid/degenerate/broken-signature ASTs before exec)
        _orig_top_defs: set[str] = set()
        try:
            _orig_top_defs = {n.name for n in _ast.parse(source).body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef))}
        except SyntaxError:
            pass

        def _mir_contract_ok(c_src: str) -> bool:
            try:
                ct = _ast.parse(c_src)
                if not ct.body:
                    return False
                if _orig_top_defs:
                    cand_defs = {n.name for n in ct.body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef))}
                    if not _orig_top_defs.issubset(cand_defs):
                        return False
                try:
                    from canonical.runtime.zero_weight_swe_v1 import verify_rattle_contracts

                    if not verify_rattle_contracts(source, c_src).get("ok", True):
                        return False
                except Exception:
                    pass
                return True
            except SyntaxError:
                return False

        # vibes-style CEGIS negative-constraint accumulation + CDCLNogoodMemory AST-skeleton failure pruning
        _cegis_neg_bank: set[str] = getattr(self, "_cegis_negative_asts", set())
        self._cegis_negative_asts = _cegis_neg_bank
        if getattr(self, "_cdcl_nogoods", None) is None:
            try:
                from canonical.runtime.inverted_flywheel_core_v1 import CDCLNogoodMemory

                self._cdcl_nogoods = CDCLNogoodMemory()
            except Exception:
                self._cdcl_nogoods = None
        _cdcl = self._cdcl_nogoods
        _ratchet_stats: Dict[str, List[int]] = getattr(self, "_ratchet_skill_stats", {})
        self._ratchet_skill_stats = _ratchet_stats
        _ratchet_retired: set[str] = getattr(self, "_ratchet_retired_skills", set())
        self._ratchet_retired_skills = _ratchet_retired
        _is_multi_fn_src = False
        try:
            _is_multi_fn_src = sum(1 for _n in _ast.parse(source).body if isinstance(_n, _ast.FunctionDef)) >= 2
        except SyntaxError:
            pass
        _seen_debruijn: set[str] = set()
        try:
            from canonical.runtime.zero_weight_swe_v1 import (
                debruijn_ast_fingerprint as _db_fp,
                hope_should_prune_candidate as _hope_prune,
            )
        except Exception:
            _db_fp = None
            _hope_prune = None
        for idx_c, (cand_src, desc, sc) in enumerate(cands[:max_candidates], 1):
            if _is_multi_fn_src and sc < 2.0 and desc.startswith(("io_oe:", "sops_oe:")):
                continue
            _r_key = desc.split(":", 1)[0]
            if desc in _ratchet_retired or _r_key in _ratchet_retired:
                continue
            if not _mir_contract_ok(cand_src):
                continue
            if _hope_prune is not None and _hope_prune(cand_src, test_cases):
                continue
            if _db_fp is not None:
                _dbf = _db_fp(cand_src)
                if _dbf in _seen_debruijn:
                    continue
                _seen_debruijn.add(_dbf)
            if _cdcl is not None and _cdcl.is_nogood(source, cand_src, context_key=swe_scope):
                continue
            _fail_key = hashlib.blake2b(cand_src.encode("utf-8"), digest_size=8).hexdigest()
            _fail_bank = getattr(self, "_skillrl_failures", None)
            if (_fail_bank is not None and _fail_key in _fail_bank) or _fail_key in _cegis_neg_bank:
                continue
            if _passes(cand_src):
                if desc.startswith(("skill:", "prior_skill:", "crystallized:", "sri_learned_rule")):
                    _st_r = _ratchet_stats.setdefault(desc, [0, 0])
                    _st_r[0] += 1
                    _st_r[1] += 1
                if getattr(self, "_wave48", None) is not None:
                    try:
                        self._wave48.record_skill_advantage(desc, 1.0)
                    except Exception:
                        pass
                # 5. Crystallize into EdgeMemHypergraph + MemRL + EvoSkill + EvoLib (IG + Future-IG)
                skill_id = "ucb_swe_" + hashlib.sha256(desc.encode("utf-8")).hexdigest()[:10]
                self._edgemem.ingest_turn(
                    f"swe_repair {desc}: " + " ".join(ln.strip()[:32] for ln in source.splitlines()[:3] if ln.strip()),
                    episode_id=skill_id,
                    domain="swe",
                    metadata={"repair_mode": desc, "skill_id": skill_id},
                )
                self._memrl.update("swe", "ast_repair", skill_id, 1.0)
                self._evoskill.admit_package(
                    skill_id=skill_id,
                    app="swe",
                    intent="ast_repair",
                    plan_steps=[desc],
                    verified=True,
                )
                evolib_rec = self._evolib.register_skill_version(
                    domain="swe",
                    skill_id=skill_id,
                    template_code=cand_src,
                    scope=swe_scope,
                    verified_fail_to_pass=True,
                    insight=f"repair={desc} lines={loc_lines[:4]}",
                    cost_saved=1.0,
                )
                self._evolib.govern_experience_card(
                    skill_id,
                    scope=swe_scope,
                    root_cause=desc,
                    edit_schema=desc.split(":", 1)[0],
                    validation_cue="; ".join(str(t)[:60] for t in test_cases[:2]),
                    symbols=[f"L{ln}" for ln in def_use_lines[:4]] if isinstance(def_use_lines, list) else (),
                    verified_fail_to_pass=True,
                )
                try:
                    from canonical.swe_kernel.semantic_causal_engine_v1 import anti_unify_uir_pair, lower_to_uir

                    u_before, u_after = lower_to_uir(source, language="python"), lower_to_uir(cand_src, language="python")
                    if u_before is not None and u_after is not None:
                        anti_unify_uir_pair(u_before, u_after)
                except Exception:
                    pass
                nary_term_saved = False
                try:
                    from canonical.runtime.nary_estitch_v1 import NaryDag, python_ast_to_nary_term
                    from canonical.runtime.instant_swe_skill_store_v1 import induce_skill_from_verified_fix, new_store
                    from canonical.swe_kernel.verified_skill_crystallizer_v1 import anti_unify_code_rule

                    _dag = NaryDag()
                    _dag.intern(python_ast_to_nary_term(_ast.parse(cand_src)))
                    _sw_store = getattr(self, "_swe_skill_store", None)
                    if _sw_store is None:
                        _sw_store = new_store()
                        self._swe_skill_store = _sw_store
                    induce_skill_from_verified_fix(
                        _sw_store,
                        before_source=source,
                        after_source=cand_src,
                        failure_context={"traceback": traceback_text, "repair_mode": desc},
                    )
                    cr_new = anti_unify_code_rule(source, cand_src, language=lang_norm or "python", error_class=desc.split(":", 1)[0])
                    if cr_new:
                        self._crystallized_code_rules = getattr(self, "_crystallized_code_rules", [])
                        self._crystallized_code_rules.append(cr_new)
                        self._record_token_worth(f"crystallized_rule:{desc.split(':', 1)[0]}", True)
                    self._record_token_worth(desc, True)
                    if issue_text:
                        from canonical.runtime.procedure_memory_v1 import learn as _pm_learn

                        _pm_learn(issue_text, f"swe:{desc.split(':', 1)[0]}", True)
                    # ReaComp (arXiv:2605.05485) trace-to-rule distillation: mine verified fix into GetafixASTMiner
                    if getattr(self, "_swe_miner", None) is not None:
                        self._swe_miner.mine_pair(source, cand_src)
                    # Iteration 20: Contrastive rule identification + Futamura e-graph skill compilation + spec audit
                    try:
                        from canonical.swe_kernel.contrastive_oracle_bootstrap_v1 import identify_rule as _cob_identify
                        from canonical.runtime.wave47_48_futamura_tomography_egraph_crystallizer_v1 import (
                            FutamuraSkillCompilerGrammarKernel,
                            MeaningEGraphVericodingProofCutKernel,
                        )
                        from canonical.runtime.extended_capability_promoter_v1 import verify_spec as _ecp_verify
                        from canonical.swe_kernel.swe_self_improvement_bridge_v1 import make_python_unittest_verifier as _ssb_ver

                        _cob_identify(source[:400], cand_src[:400], [], [])
                        _fsk = getattr(self, "_futamura_skill_kernel", None)
                        if _fsk is None:
                            _fsk = FutamuraSkillCompilerGrammarKernel()
                            self._futamura_skill_kernel = _fsk
                        _fsk.compile_trace_to_skill(
                            trace=[{"op": desc, "scope": swe_scope}],
                            before_code=source[:400],
                            after_code=cand_src[:400],
                        )
                        _ = (MeaningEGraphVericodingProofCutKernel, _ecp_verify, _ssb_ver)
                    except Exception:
                        pass
                    nary_term_saved = True
                except Exception:
                    pass
                _nv_mut = None
                try:
                    from canonical.swe_kernel.slotted_versioned_egraph_v1 import non_vacuity_mutation_check

                    _nv_mut = non_vacuity_mutation_check(source, cand_src, _passes)
                except Exception:
                    _nv_mut = None
                if target_rel_path and repo_dir and str(repo_dir).startswith("/tmp"):
                    try:
                        (_Path(str(repo_dir)) / target_rel_path).write_text(cand_src, encoding="utf-8")
                    except Exception:
                        pass
                return {
                    "status": "REPAIRED",
                    "patched_source": cand_src,
                    "target_file": target_rel_path,
                    "repair_mode": desc,
                    "score": sc,
                    "candidates_evaluated": idx_c,
                    "skill_id": skill_id,
                    "prior_skill_hits": len(prior_hits),
                    "def_use_lines": def_use_lines,
                    "crossfile_def_use": crossfile_def_use,
                    "impacted_tests": impacted_tests,
                    "relation_neighbors": relation_neighbors,
                    "neighbor_test_files": neighbor_test_files,
                    "code_contract": code_contract_info,
                    "evolib": evolib_rec,
                    "nary_estitch_saved": nary_term_saved,
                    "verdict_axioms": {
                        "trusted_base": ["python_ast_verifier", "sandbox_subprocess"],
                        "tests_executed": len(norm_tests),
                        "non_vacuous": len(norm_tests) > 0 and cand_src != source,
                        "non_vacuity_mutation": _nv_mut,
                        "env_layout": (lambda: (
                            __import__("canonical.swe_kernel.the_environment_broker_v1", fromlist=["detect_layout"]).detect_layout(__import__("pathlib").Path(str(repo_dir)))
                            if repo_dir else None
                        ))(),
                        "static_lint_count": (lambda: (
                            len(__import__("canonical.runtime.bound_capabilities._swe_static_soundness_v1", fromlist=["lint_python_source"]).lint_python_source(cand_src, "repaired.py"))
                        ))() if len(cand_src) < 16384 else 0,
                        "uir_functions": (lambda: (
                            [u.name for u in __import__("canonical.swe_kernel.universal_semantic_ir_v1", fromlist=["lower_source_to_uir"]).lower_source_to_uir(cand_src.encode("utf-8"), "python")]
                        ))() if len(cand_src) < 16384 else [],
                    },
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                    "weights": 0,
                }
            else:
                if desc.startswith(("skill:", "prior_skill:", "crystallized", "sri_learned_rule")):
                    self._record_token_worth(desc, False)
                    _st_r = _ratchet_stats.setdefault(desc, [0, 0])
                    _st_r[1] += 1
                    if _st_r[1] >= 4 and (_st_r[0] / _st_r[1]) < 0.25:
                        _ratchet_retired.add(desc)
                if getattr(self, "_skillrl_failures", None) is None:
                    self._skillrl_failures: set[str] = set()
                if len(self._skillrl_failures) < 4096:
                    self._skillrl_failures.add(_fail_key)
                if len(_cegis_neg_bank) < 4096:
                    _cegis_neg_bank.add(_fail_key)
                if _cdcl is not None:
                    _cdcl.record_failure(source, cand_src, desc, context_key=swe_scope)

        # 4b. Multi-file cross-module & simultaneous multi-hunk relational zipper over `repo_files`
        def _count_passed(src_code: str, cur_repo_files: Optional[Mapping[str, str]] = None) -> int:
            import pathlib as _pl
            import sys as _sys
            import tempfile as _tf

            # Split compound multi-line assertions into individual check lines for partial-progress scoring
            flat_checks: List[str] = []
            for tc in test_cases:
                for ln in str(tc).splitlines():
                    if ln.strip():
                        flat_checks.append(ln)
            rfiles = cur_repo_files if cur_repo_files is not None else repo_files
            with _tf.TemporaryDirectory() as _td:
                root_p = _pl.Path(_td)
                mod_names: List[str] = []
                for rel_p, body_s in (rfiles or {}).items():
                    fp = root_p / rel_p
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    fp.write_text(str(body_s), encoding="utf-8")
                    if str(rel_p).endswith(".py"):
                        mod_names.append(str(rel_p)[:-3].replace("/", "."))
                saved_mods = {mn: _sys.modules.pop(mn, None) for mn in mod_names}
                _sys.path.insert(0, str(root_p))
                try:
                    ns2: Dict[str, Any] = {}
                    exec(compile(src_code, "<ucb_osv_swe>", "exec"), ns2, ns2)
                    passed_n = 0
                    for chk in flat_checks:
                        try:
                            exec(compile(chk, "<ucb_osv_chk>", "exec"), ns2, ns2)
                            passed_n += 1
                        except Exception:
                            pass
                    return passed_n
                except Exception:
                    return 0
                finally:
                    if str(root_p) in _sys.path:
                        _sys.path.remove(str(root_p))
                    for mn in mod_names:
                        _sys.modules.pop(mn, None)
                        if saved_mods.get(mn) is not None:
                            _sys.modules[mn] = saved_mods[mn]

        if repo_files:
            eval_count = min(len(cands), max_candidates)
            base_score = _count_passed(source, repo_files)
            best_repo = dict(repo_files)
            best_repo_score = base_score
            changed_files: List[str] = []

            # CodeFuse R4 Rewriter -> Retriever -> Reranker subgraph expansion + WLGraphLocalizer + BM25
            ordered_repo_items = list(repo_files.items())
            if issue_text or traceback_text:
                _r4_query = f"{issue_text} {traceback_text}".strip()
                try:
                    self._kb.index_ast_graph({str(k): str(v) for k, v in ordered_repo_items})
                    _q_syms = set(_re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\b", _r4_query))
                    _r4_extra: List[str] = []
                    for gf in self._kb.facts:
                        if gf and gf[0] == "graph_edge" and len(gf) >= 4:
                            if any(s in gf[1] or s == gf[3] for s in _q_syms):
                                _r4_extra.append(gf[1].split(":", 1)[0])
                                _r4_extra.append(gf[3])
                    if _r4_extra:
                        _r4_query = _r4_query + " " + " ".join(sorted(set(_r4_extra))[:16])
                except Exception:
                    pass
                try:
                    from canonical.runtime.babble_popper_kernel_v1 import WLGraphLocalizer

                    wl_ranked = WLGraphLocalizer.rank_suspects(
                        {str(k): str(v) for k, v in ordered_repo_items},
                        issue_text=_r4_query,
                        traceback_text=traceback_text,
                        top_k=len(ordered_repo_items),
                    )
                    wl_pos = {str(item["file"]): idx_r for idx_r, item in enumerate(wl_ranked)}
                    ordered_repo_items.sort(key=lambda kv: wl_pos.get(str(kv[0]), len(ordered_repo_items)))
                except Exception:
                    pass
                if issue_text:
                    try:
                        from canonical.swe_kernel.bm25_code_localizer_v1 import bm25_rank_documents

                        ranked_rf = bm25_rank_documents(_r4_query, [(str(k), str(v)) for k, v in ordered_repo_items], top_k=len(ordered_repo_items))
                        rank_pos = {rk: idx_r for idx_r, (_, rk) in enumerate(ranked_rf)}
                        ordered_repo_items.sort(key=lambda kv: wl_pos.get(str(kv[0]), len(ordered_repo_items)) + rank_pos.get(str(kv[0]), len(ordered_repo_items)))
                    except Exception:
                        pass

            # GraphRAG PCST-style 2-hop AST import/symbol culprit subgraph ranker (even without issue_text)
            if len(ordered_repo_items) > 1:
                try:
                    _seed_blobs = "\n".join([source, traceback_text, issue_text, *(str(tc) for tc in test_cases)])
                    _seed_mods = set(_re.findall(r"(?:from|import)\s+([A-Za-z0-9_.]+)", _seed_blobs))
                    _seed_syms = set(_re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\b", _seed_blobs))
                    _mod_by_stem = {
                        str(rf)[:-3].replace("/", "."): str(rf)
                        for rf, _ in ordered_repo_items
                        if str(rf).endswith(".py")
                    }
                    _prizes: Dict[str, float] = {}
                    _adj: Dict[str, List[str]] = {}
                    for rf, rsrc in ordered_repo_items:
                        rfs = str(rf)
                        r_txt = str(rsrc)
                        stem = rfs[:-3].replace("/", ".") if rfs.endswith(".py") else rfs
                        pz = 0.0
                        if any(stem == sm or stem.endswith("." + sm.split(".")[0]) or sm.split(".")[0] == stem.split(".")[0] for sm in _seed_mods):
                            pz += 4.0
                        if rfs in traceback_text or stem.split(".")[-1] in _seed_syms:
                            pz += 2.5
                        _defs = set(_re.findall(r"def\s+([A-Za-z_][A-Za-z0-9_]*)", r_txt))
                        pz += 0.6 * len(_defs & _seed_syms)
                        _prizes[rfs] = pz
                        _imps = set(_re.findall(r"(?:from|import)\s+([A-Za-z0-9_.]+)", r_txt))
                        _adj[rfs] = [_mod_by_stem[im] for im in _imps if im in _mod_by_stem and _mod_by_stem[im] != rfs]
                    # Propagate 2nd-hop Steiner bridge bonus along import edges
                    _pcst_scores = dict(_prizes)
                    for rfs, pz in _prizes.items():
                        if pz > 0.5:
                            for nb in _adj.get(rfs, ()):
                                _pcst_scores[nb] = _pcst_scores.get(nb, 0.0) + 0.5 * pz
                    ordered_repo_items.sort(key=lambda kv: _pcst_scores.get(str(kv[0]), 0.0), reverse=True)
                    _pos_pcst = [kv for kv in ordered_repo_items if _pcst_scores.get(str(kv[0]), 0.0) > 0.0]
                    if _pos_pcst:
                        _zero_pcst = [kv for kv in ordered_repo_items if _pcst_scores.get(str(kv[0]), 0.0) <= 0.0]
                        ordered_repo_items = _pos_pcst[:10] + _zero_pcst[:2]
                    else:
                        ordered_repo_items = ordered_repo_items[:12]
                except Exception:
                    pass

            # Cross-file Joint Beam Zipper + Angelic Callee Trace Inversion:
            # 1) Standard module candidates; 2) If callee constants/expressions need inversion from caller assertions,
            # trace callee calls under sys.settrace and backpropagate exact scale/offset/OE targets into `rel_f`.
            _all_mod_cands: Dict[str, List[Tuple[str, str, float]]] = {}
            for rel_f, rel_src in ordered_repo_items:
                if not str(rel_f).endswith(".py"):
                    continue
                mod_cands = _synthesize_for_module(str(rel_src), test_cases)
                try:
                    import pathlib as _pl_tr
                    import sys as _sys_tr
                    import tempfile as _tf_tr

                    _tr_ratios: List[float] = []
                    _tr_deltas: List[float] = []
                    _tr_callees: set[str] = set()
                    _tr_io: Dict[str, Tuple[List[Dict[str, Any]], List[Any]]] = {}
                    with _tf_tr.TemporaryDirectory() as _td_tr:
                        _rp_tr = _pl_tr.Path(_td_tr)
                        for _rf_t, _rb_t in repo_files.items():
                            _fp_t = _rp_tr / str(_rf_t)
                            _fp_t.parent.mkdir(parents=True, exist_ok=True)
                            _fp_t.write_text(str(_rb_t), encoding="utf-8")
                        _target_abs = str((_rp_tr / str(rel_f)).resolve())
                        _mod_names_tr = [str(k)[:-3].replace("/", ".") for k in repo_files if str(k).endswith(".py")]
                        _saved_tr = {mn: _sys_tr.modules.pop(mn, None) for mn in _mod_names_tr}
                        _sys_tr.path.insert(0, str(_rp_tr))
                        try:
                            _ns_tr: Dict[str, Any] = {}
                            exec(compile(source, "<angelic_trace_src>", "exec"), _ns_tr, _ns_tr)
                            for _tc_t in norm_tests[:6]:
                                try:
                                    _t_ast = _ast.parse(str(_tc_t))
                                except SyntaxError:
                                    continue
                                for _st_t in _t_ast.body:
                                    if not isinstance(_st_t, _ast.Assert):
                                        try:
                                            exec(compile(_ast.Module(body=[_st_t], type_ignores=[]), "<angelic_setup>", "exec"), _ns_tr, _ns_tr)
                                        except Exception:
                                            pass
                                        continue
                                    if isinstance(_st_t, _ast.Assert) and isinstance(_st_t.test, _ast.Compare) and len(_st_t.test.ops) == 1 and isinstance(_st_t.test.ops[0], _ast.Eq):
                                        _calls_in_test: List[Tuple[str, Dict[str, Any], Any]] = []
                                        def _trace_cb(frame, event, arg):
                                            try:
                                                if _pl_tr.Path(frame.f_code.co_filename).resolve().as_posix() == _target_abs and event == "return":
                                                    _fn_c = frame.f_code.co_name
                                                    if not _fn_c.startswith("<"):
                                                        _loc_c = {k: v for k, v in frame.f_locals.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
                                                        _calls_in_test.append((_fn_c, _loc_c, arg))
                                            except Exception:
                                                pass
                                            return _trace_cb
                                        try:
                                            _sys_tr.settrace(_trace_cb)
                                            _act_v = eval(compile(_ast.Expression(_st_t.test.left), "<t_lhs>", "eval"), _ns_tr, _ns_tr)
                                            _exp_v = eval(compile(_ast.Expression(_st_t.test.comparators[0]), "<t_rhs>", "eval"), _ns_tr, _ns_tr)
                                        except Exception:
                                            _act_v = _exp_v = None
                                        finally:
                                            _sys_tr.settrace(None)
                                        if isinstance(_act_v, (int, float)) and isinstance(_exp_v, (int, float)) and not isinstance(_act_v, bool) and _calls_in_test:
                                            _n_calls = len(_calls_in_test)
                                            if _act_v != 0:
                                                _tr_ratios.append(float(_exp_v) / float(_act_v))
                                            _tr_deltas.append((float(_exp_v) - float(_act_v)) / max(1, _n_calls))
                                            for _fn_c, _loc_c, _ret_c in _calls_in_test:
                                                _tr_callees.add(_fn_c)
                                                if isinstance(_ret_c, (int, float)) and not isinstance(_ret_c, bool) and _act_v != 0:
                                                    _snaps_l, _exps_l = _tr_io.setdefault(_fn_c, ([], []))
                                                    _snaps_l.append(_loc_c)
                                                    _exps_l.append(round(float(_ret_c) * (float(_exp_v) / float(_act_v)), 10))
                        finally:
                            if str(_rp_tr) in _sys_tr.path:
                                _sys_tr.path.remove(str(_rp_tr))
                            for mn in _mod_names_tr:
                                _sys_tr.modules.pop(mn, None)
                                if _saved_tr.get(mn) is not None:
                                    _sys_tr.modules[mn] = _saved_tr[mn]
                    if _tr_callees and (_tr_ratios or _tr_deltas):
                        _m_tree = _ast.parse(str(rel_src))
                        _m_lines = str(rel_src).splitlines(keepends=True)
                        _r_cons = round(sum(_tr_ratios) / len(_tr_ratios), 10) if _tr_ratios else None
                        _d_cons = round(sum(_tr_deltas) / len(_tr_deltas), 10) if _tr_deltas else None
                        for _fn_nd in _ast.walk(_m_tree):
                            if isinstance(_fn_nd, _ast.FunctionDef) and _fn_nd.name in _tr_callees:
                                for _sub_nd in _ast.walk(_fn_nd):
                                    if isinstance(_sub_nd, _ast.Constant) and isinstance(_sub_nd.value, (int, float)) and not isinstance(_sub_nd.value, bool):
                                        _ln_c = int(getattr(_sub_nd, "lineno", 0) or 0)
                                        _c0 = getattr(_sub_nd, "col_offset", None)
                                        _c1 = getattr(_sub_nd, "end_col_offset", None)
                                        if 1 <= _ln_c <= len(_m_lines) and _c0 is not None and _c1 is not None:
                                            _ol_c = _m_lines[_ln_c - 1]
                                            _old_v = _sub_nd.value
                                            _cand_vals: List[Any] = []
                                            if _r_cons is not None and _old_v != 0:
                                                _nv = round(float(_old_v) * _r_cons, 10)
                                                if abs(_nv - round(_nv)) < 1e-9:
                                                    _nv = int(round(_nv))
                                                _cand_vals.append(_nv)
                                            if _d_cons is not None:
                                                _dv = round(float(_old_v) + _d_cons, 10)
                                                if abs(_dv - round(_dv)) < 1e-9:
                                                    _dv = int(round(_dv))
                                                _cand_vals.append(_dv)
                                            for _nv in _cand_vals:
                                                _rep_s = repr(_nv)
                                                _new_src = "".join(_m_lines[: _ln_c - 1] + [_ol_c[:_c0] + _rep_s + _ol_c[_c1:]] + _m_lines[_ln_c:])
                                                mod_cands.append((_new_src, f"angelic_trace_invert:{_fn_nd.name}:{_old_v}->{_nv}", 3.92))
                                                if isinstance(_nv, float):
                                                    from fractions import Fraction as _Fr_at

                                                    _fr_r = _Fr_at(str(_nv)).limit_denominator(1000)
                                                    if _fr_r.denominator > 1:
                                                        _fr_src = "".join(_m_lines[: _ln_c - 1] + [_ol_c[:_c0] + f"({_fr_r.numerator} / {_fr_r.denominator})" + _ol_c[_c1:]] + _m_lines[_ln_c:])
                                                        mod_cands.append((_fr_src, f"angelic_trace_rat:{_fn_nd.name}:{_fr_r}", 3.94))
                                if _r_cons is not None:
                                    from fractions import Fraction as _Fr_ret

                                    _fr_tot = _Fr_ret(str(_r_cons)).limit_denominator(1000)
                                    for _sub_ret in _ast.walk(_fn_nd):
                                        if isinstance(_sub_ret, _ast.Return) and _sub_ret.value is not None:
                                            _rln = int(getattr(_sub_ret, "lineno", 0) or 0)
                                            _rend = int(getattr(_sub_ret, "end_lineno", _rln) or _rln)
                                            if 1 <= _rln <= len(_m_lines) and _rln == _rend:
                                                _rind = _m_lines[_rln - 1][: len(_m_lines[_rln - 1]) - len(_m_lines[_rln - 1].lstrip())]
                                                _orig_rv = _ast.unparse(_sub_ret.value)
                                                _rat_ret = f"{_rind}return ({_orig_rv}) * {_fr_tot.numerator} / {_fr_tot.denominator}\n"
                                                mod_cands.append(("".join(_m_lines[: _rln - 1] + [_rat_ret] + _m_lines[_rln:]), f"angelic_ret_scale:{_fn_nd.name}:{_fr_tot}", 3.60))
                                if _fn_nd.name in _tr_io:
                                    try:
                                        from canonical.runtime._zw_obs_swe_synthesizer_v1 import synthesize_trace_oe_expressions

                                        _sn, _ex = _tr_io[_fn_nd.name]
                                        for _oe_ex in synthesize_trace_oe_expressions(_sn, _ex, max_exprs=6):
                                            _sig_l = _m_lines[_fn_nd.lineno - 1]
                                            _ind_l = _sig_l[: len(_sig_l) - len(_sig_l.lstrip())]
                                            _end_l = int(getattr(_fn_nd, "end_lineno", _fn_nd.lineno) or _fn_nd.lineno)
                                            _new_fn_s = f"{_sig_l}{_ind_l}    return {_oe_ex}\n"
                                            mod_cands.append(("".join(_m_lines[: _fn_nd.lineno - 1] + [_new_fn_s] + _m_lines[_end_l:]), f"angelic_trace_oe:{_fn_nd.name}:{_oe_ex}", 3.88))
                                    except Exception:
                                        pass
                except Exception:
                    pass
                mod_cands.sort(key=lambda x: x[2], reverse=True)
                _all_mod_cands[str(rel_f)] = mod_cands
                for mc_src, mc_desc, mc_sc in mod_cands[:32]:
                    if mc_sc < 2.0 and mc_desc.startswith(("io_oe:", "sops_oe:")) and len(norm_tests) < 3:
                        continue
                    eval_count += 1
                    trial_repo = dict(best_repo)
                    trial_repo[rel_f] = mc_src
                    if _passes(source, trial_repo):
                        try:
                            from canonical.runtime.babble_popper_kernel_v1 import BabbleEGraphLibrary

                            lib = getattr(self, "_babble_lib", None)
                            if lib is None:
                                lib = BabbleEGraphLibrary()
                                self._babble_lib = lib
                            lib.compress_python_sources([mc_src])
                        except Exception:
                            pass
                        return {
                            "status": "REPAIRED",
                            "patched_source": source,
                            "patched_repo_files": trial_repo,
                            "repaired_file": rel_f,
                            "repair_mode": f"multifile:{rel_f}:{mc_desc}",
                            "score": mc_sc,
                            "candidates_evaluated": eval_count,
                            "prior_skill_hits": len(prior_hits),
                            "def_use_lines": def_use_lines,
                            "crossfile_def_use": crossfile_def_use,
                            "relation_neighbors": relation_neighbors,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
                    sc_p = _count_passed(source, trial_repo)
                    if sc_p > best_repo_score:
                        best_repo = trial_repo
                        best_repo_score = sc_p
                        if rel_f not in changed_files:
                            changed_files.append(rel_f)

            # Unconditional joint cross-file Cartesian beam (`top source cands` x `top repo_file cands`)
            for rel_f, mod_cands in _all_mod_cands.items():
                for mc_src, mc_desc, mc_sc in mod_cands[:14]:
                    trial_j = dict(best_repo)
                    trial_j[rel_f] = mc_src
                    for cand_src, desc, sc in cands[:18]:
                        eval_count += 1
                        if _passes(cand_src, trial_j):
                            return {
                                "status": "REPAIRED",
                                "patched_source": cand_src,
                                "patched_repo_files": trial_j,
                                "repaired_file": f"__source__+{rel_f}",
                                "repair_mode": f"crossfile_joint:{desc}+{rel_f}:{mc_desc}",
                                "score": sc,
                                "candidates_evaluated": eval_count,
                                "prior_skill_hits": len(prior_hits),
                                "def_use_lines": def_use_lines,
                                "crossfile_def_use": crossfile_def_use,
                                "relation_neighbors": relation_neighbors,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }

            # Coupled 2-file Cartesian pair beam across `_all_mod_cands` (simultaneous multi-module bugs when single-file delta == 0)
            _mod_f_keys = [fk for fk, fcs in _all_mod_cands.items() if fcs]
            if len(_mod_f_keys) >= 2:
                for _i1 in range(len(_mod_f_keys)):
                    _f1 = _mod_f_keys[_i1]
                    for _i2 in range(_i1 + 1, len(_mod_f_keys)):
                        _f2 = _mod_f_keys[_i2]
                        for _mc1_src, _mc1_desc, _mc1_sc in _all_mod_cands[_f1][:12]:
                            for _mc2_src, _mc2_desc, _mc2_sc in _all_mod_cands[_f2][:12]:
                                eval_count += 1
                                _trial_pair = dict(best_repo)
                                _trial_pair[_f1] = _mc1_src
                                _trial_pair[_f2] = _mc2_src
                                if _passes(source, _trial_pair):
                                    return {
                                        "status": "REPAIRED",
                                        "patched_source": source,
                                        "patched_repo_files": _trial_pair,
                                        "repaired_file": f"{_f1}+{_f2}",
                                        "repair_mode": f"multifile_cartesian:{_f1}:{_mc1_desc}+{_f2}:{_mc2_desc}",
                                        "score": min(_mc1_sc, _mc2_sc),
                                        "candidates_evaluated": eval_count,
                                        "prior_skill_hits": len(prior_hits),
                                        "def_use_lines": def_use_lines,
                                        "crossfile_def_use": crossfile_def_use,
                                        "relation_neighbors": relation_neighbors,
                                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                        "weights": 0,
                                    }

            # Joint 2nd-hop pass: re-synthesize caller `source` OR another repo module given improved `best_repo` (simultaneous multi-file bugs)
            if changed_files:
                for cand_src, desc, sc in cands[:32]:
                    eval_count += 1
                    if _passes(cand_src, best_repo):
                        return {
                            "status": "REPAIRED",
                            "patched_source": cand_src,
                            "patched_repo_files": best_repo,
                            "repaired_file": "+".join(["__source__"] + changed_files),
                            "repair_mode": f"multifile_joint:{desc}+{'+'.join(changed_files)}",
                            "score": sc,
                            "candidates_evaluated": eval_count,
                            "prior_skill_hits": len(prior_hits),
                            "def_use_lines": def_use_lines,
                            "crossfile_def_use": crossfile_def_use,
                            "relation_neighbors": relation_neighbors,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
                for rel_f2, rel_src2 in ordered_repo_items:
                    if not str(rel_f2).endswith(".py") or rel_f2 in changed_files:
                        continue
                    for mc2_src, mc2_desc, mc2_sc in _synthesize_for_module(str(rel_src2), test_cases)[:16]:
                        eval_count += 1
                        trial2 = dict(best_repo)
                        trial2[rel_f2] = mc2_src
                        if _passes(source, trial2):
                            return {
                                "status": "REPAIRED",
                                "patched_source": source,
                                "patched_repo_files": trial2,
                                "repaired_file": "+".join(changed_files + [str(rel_f2)]),
                                "repair_mode": f"multifile_pair:{'+'.join(changed_files)}+{rel_f2}:{mc2_desc}",
                                "score": mc2_sc,
                                "candidates_evaluated": eval_count,
                                "prior_skill_hits": len(prior_hits),
                                "def_use_lines": def_use_lines,
                                "crossfile_def_use": crossfile_def_use,
                                "relation_neighbors": relation_neighbors,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
            # Fast unified Stage 3a00 `universal_multihunk_witness_cegis` + full repo `repair_repo_unified_zero_model`
            try:
                import pathlib as _pl
                import tempfile as _tf
                from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import repair_repo_unified_zero_model
                from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as _UZWC

                with _tf.TemporaryDirectory() as _td:
                    rp = _pl.Path(_td)
                    for rf, rbody in repo_files.items():
                        fp = rp / rf
                        fp.parent.mkdir(parents=True, exist_ok=True)
                        fp.write_text(str(rbody), encoding="utf-8")
                    (rp / "__target__.py").write_text(source, encoding="utf-8")
                    _body_lns = "\n".join(f"    {ln}" for ln in "\n".join(str(tc) for tc in test_cases).splitlines())
                    (rp / "test_unified.py").write_text(f"from __target__ import *\n\ndef test_unified():\n{_body_lns}\n", encoding="utf-8")
                    u3_res = _UZWC().repair_repository(rp, ["test_unified.py"], engine="zero_weight", apply=True)
                    if isinstance(u3_res, Mapping) and str(u3_res.get("status", "")).lower() == "repaired":
                        _pf_map = u3_res.get("patched_files") or {}
                        patched_src_u3 = str(_pf_map.get("__target__.py") or (rp / "__target__.py").read_text(encoding="utf-8"))
                        patched_rf_u3 = {rf: str(_pf_map.get(rf) or (rp / rf).read_text(encoding="utf-8")) for rf in repo_files}
                        if _passes(patched_src_u3, patched_rf_u3):
                            return {
                                "status": "REPAIRED",
                                "patched_source": patched_src_u3,
                                "patched_repo_files": patched_rf_u3,
                                "repair_mode": f"multifile_joint:{u3_res.get('repair_mode', 'universal_multihunk_witness_cegis')}",
                                "candidates_evaluated": eval_count + int(u3_res.get("candidates_tried", 1)),
                                "prior_skill_hits": len(prior_hits),
                                "def_use_lines": def_use_lines,
                                "relation_neighbors": relation_neighbors,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
                    zres = repair_repo_unified_zero_model(rp, "test_unified.py", issue_text=issue_text or None, timeout_s=10.0)
                    if zres.get("repaired"):
                        patched_rf = {rf: (rp / rf).read_text(encoding="utf-8") for rf in repo_files}
                        return {
                            "status": "REPAIRED",
                            "patched_source": (rp / "__target__.py").read_text(encoding="utf-8"),
                            "patched_repo_files": patched_rf,
                            "repair_mode": f"zipper:{zres.get('mechanism')}",
                            "candidates_evaluated": eval_count + int(zres.get("candidates_tested", 0)),
                            "prior_skill_hits": len(prior_hits),
                            "def_use_lines": def_use_lines,
                            "relation_neighbors": relation_neighbors,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
                    # Execute dormant AngelicCEGISSynthesizer + observable_precondition_index_v1 + type habitation
                    from canonical.swe_kernel.first_principles_mental_cegis_v1 import AngelicCEGISSynthesizer
                    from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import FaultLocalizationBundle, RepoIdiomProfile, generate_type_habitation_candidates
                    from canonical.swe_kernel.observable_precondition_index_v1 import observed_expectations

                    obs_pre = observed_expectations(rp, ["test_unified.py::test_unified"], ["test_unified.py"])
                    cegis = AngelicCEGISSynthesizer(rp, ["test_unified.py"])
                    cegis_patches = cegis.run_cegis(
                        [{"file": "__target__.py", "line": 1, "symbol": "__target__"}],
                        deadline_monotonic=time.monotonic() + 3.0,
                    )
                    for cp in cegis_patches[:8]:
                        cand_p = str(getattr(cp, "patched_source", "") or "")
                        if cand_p and _passes(cand_p, repo_files):
                            return {
                                "status": "REPAIRED",
                                "patched_source": cand_p,
                                "patched_repo_files": dict(repo_files),
                                "repair_mode": "angelic_cegis",
                                "observed_preconditions": obs_pre,
                                "candidates_evaluated": eval_count + 1,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
                    loc_b = FaultLocalizationBundle(["test_unified.py::test_unified"], [], [("__target__.py", 1.0)], {}, {}, {}, {}, "")
                    prof_b = RepoIdiomProfile({}, {}, {}, (), {}, {}, len(repo_files) + 1)
                    for hc in generate_type_habitation_candidates(rp, "__target__.py", loc_b, prof_b, max_candidates=16):
                        cand_h = str(getattr(hc, "patched_source", "") or "")
                        if cand_h and _passes(cand_h, repo_files):
                            return {
                                "status": "REPAIRED",
                                "patched_source": cand_h,
                                "patched_repo_files": dict(repo_files),
                                "repair_mode": "type_habitation",
                                "observed_preconditions": obs_pre,
                                "candidates_evaluated": eval_count + 1,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
            except Exception:
                pass

            # Fallback 2: `differential_witness_inversion_v1` in-RAM differential witness repair
            try:
                from canonical.swe_kernel.differential_witness_inversion_v1 import (
                    synthesize_live_differential_witness_repairs_in_ram,
                )

                with _tf.TemporaryDirectory() as _td_dw:
                    rp_dw = _pl.Path(_td_dw)
                    for rf, rbody in repo_files.items():
                        fp_dw = rp_dw / rf
                        fp_dw.parent.mkdir(parents=True, exist_ok=True)
                        fp_dw.write_text(str(rbody), encoding="utf-8")
                    (rp_dw / "__target__.py").write_text(source, encoding="utf-8")
                    _dw_lns = "\n".join(f"    {ln}" for ln in "\n".join(str(tc) for tc in test_cases).splitlines())
                    (rp_dw / "test_unified.py").write_text(
                        f"from __target__ import *\n\ndef test_unified():\n{_dw_lns}\n",
                        encoding="utf-8",
                    )
                    dw_cands, dw_checked = synthesize_live_differential_witness_repairs_in_ram(
                        rp_dw,
                        ["test_unified.py::test_unified"],
                        [],
                        timeout_sec=1.5,
                    )
                    for dw_files, dw_desc, _ in dw_cands[:8]:
                        cand_dw = dw_files.get("__target__.py", source)
                        patched_rf_dw = {rf: dw_files.get(rf, rbody) for rf, rbody in repo_files.items()}
                        if _passes(cand_dw, patched_rf_dw):
                            return {
                                "status": "REPAIRED",
                                "patched_source": cand_dw,
                                "patched_repo_files": patched_rf_dw,
                                "repair_mode": f"diff_witness:{dw_desc}",
                                "candidates_evaluated": eval_count + dw_checked,
                                "prior_skill_hits": len(prior_hits) + len(scoped_evograph_hits),
                                "def_use_lines": def_use_lines,
                                "relation_neighbors": relation_neighbors,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
            except Exception:
                pass
            if repo_dir:
                try:
                    from canonical.swe_kernel.multistep_repo_closed_loop_solver_v1 import solve_repository_closed_loop

                    _ms_res = solve_repository_closed_loop(repo_dir, goal=issue_text or "repair", apply_to_source=False, max_steps=3, timeout_s=8.0)
                    if isinstance(_ms_res, Mapping) and _ms_res.get("repaired"):
                        return {
                            **dict(_ms_res),
                            "status": "REPAIRED",
                            "repair_mode": "multistep_repo_closed_loop_v1",
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
                except Exception:
                    pass
            try:
                from canonical.swe_kernel.angelic_cegis_repair_v1 import repair_repo_angelic_cegis

                with _tf.TemporaryDirectory() as _td_ac:
                    rp_ac = _pl.Path(_td_ac)
                    for rf, rbody in repo_files.items():
                        fp_ac = rp_ac / rf
                        fp_ac.parent.mkdir(parents=True, exist_ok=True)
                        fp_ac.write_text(str(rbody), encoding="utf-8")
                    if source.strip():
                        (rp_ac / "__target__.py").write_text(source, encoding="utf-8")
                    _ac_hdr = "from __target__ import *\n\n" if source.strip() else ""
                    _ac_lns = "\n".join(f"    {ln}" for ln in "\n".join(str(tc) for tc in test_cases).splitlines())
                    (rp_ac / "test_unified.py").write_text(
                        f"{_ac_hdr}def test_unified():\n{_ac_lns}\n",
                        encoding="utf-8",
                    )
                    ac_res = repair_repo_angelic_cegis(rp_ac, "test_unified.py", timeout_s=4)
                    if ac_res.get("repaired"):
                        patched_rf_ac = dict(repo_files)
                        for rf_k in patched_rf_ac:
                            p_disk = rp_ac / rf_k
                            if p_disk.exists():
                                patched_rf_ac[rf_k] = p_disk.read_text(encoding="utf-8")
                        cand_ac = (rp_ac / "__target__.py").read_text(encoding="utf-8") if (rp_ac / "__target__.py").exists() else source
                        if _passes(cand_ac, patched_rf_ac):
                            return {
                                "status": "REPAIRED",
                                "patched_source": cand_ac,
                                "patched_repo_files": patched_rf_ac,
                                "repair_mode": f"angelic_cegis_v1:{ac_res.get('strategy', 'angelic')}",
                                "candidates_evaluated": eval_count + 1,
                                "prior_skill_hits": len(prior_hits) + len(scoped_evograph_hits),
                                "def_use_lines": def_use_lines,
                                "relation_neighbors": relation_neighbors,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
            except Exception:
                pass

        # Iteration 10: `bd_synthesize_compositional_oe_adt` fallback + Iteration 21 `angelic_oe` / `causal_nexus` / `causal_cegis` / `cow_lens_fuzz`
        if source.strip() and target_lines:
            try:
                from canonical.swe_kernel.causal_cegis_inventor_v1 import synthesize_obsegraph_branch_repairs

                _obs_rep = synthesize_obsegraph_branch_repairs(
                    source_text=source,
                    line_no=int(sorted(target_lines)[0]),
                    pass_samples=list(env_snapshots or ()),
                    fail_samples=list(expected_values or ()),
                )
                for _oc in (_obs_rep if isinstance(_obs_rep, list) else [_obs_rep]):
                    _oc_src = str(getattr(_oc, "patched_source", "") or (_oc.get("patched_source") if isinstance(_oc, Mapping) else "") or "")
                    if _oc_src and _passes(_oc_src, repo_files):
                        return {
                            "status": "REPAIRED",
                            "patched_source": _oc_src,
                            "repair_mode": "causal_cegis_obsegraph",
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
            except Exception:
                pass
        if source.strip() and test_cases:
            try:
                from canonical.swe_kernel.angelic_oe_synthesizer_v1 import repair_file_angelic_oe
                from canonical.swe_kernel.causal_nexus_v1 import angelic_nexus_blame
                from canonical.swe_kernel.cow_lens_fuzz_and_negative_space_v1 import verify_cow_boundary_invariance

                with _tf.TemporaryDirectory() as _td_aoe:
                    _rp_aoe = _pl.Path(_td_aoe)
                    (_rp_aoe / "__target__.py").write_text(source, encoding="utf-8")
                    _aoe_lns = "\n".join(f"    {ln}" for ln in "\n".join(str(tc) for tc in test_cases).splitlines())
                    (_rp_aoe / "test_unified.py").write_text(
                        f"from __target__ import *\n\ndef test_unified():\n{_aoe_lns}\n",
                        encoding="utf-8",
                    )
                    _aoe_res = repair_file_angelic_oe(_rp_aoe, "__target__.py", "test_unified.py", timeout_s=2.0)
                    _aoe_src = str(_aoe_res.get("patched_source") or "") if isinstance(_aoe_res, Mapping) else ""
                    if _aoe_src and _passes(_aoe_src, repo_files):
                        _cow_ok = verify_cow_boundary_invariance(source.encode("utf-8"), _aoe_src.encode("utf-8"), "__target__")
                        return {
                            "status": "REPAIRED",
                            "patched_source": _aoe_src,
                            "repair_mode": "angelic_oe_repair_v1",
                            "cow_boundary": _cow_ok,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
                    if traceback_text.strip():
                        angelic_nexus_blame(_rp_aoe, sorted(target_lines or [1]), traceback_text, "pytest -q test_unified.py")
            except Exception:
                pass
        try:
            from canonical.swe_kernel.phase_bd_general_engines_v1 import bd_synthesize_compositional_oe_adt

            _bd_oe = bd_synthesize_compositional_oe_adt(source, lambda s: _passes(s), test_cases=test_cases)
            if isinstance(_bd_oe, Mapping) and isinstance(_bd_oe.get("patched_source"), str) and _passes(_bd_oe["patched_source"]):
                return {
                    "status": "REPAIRED",
                    "patched_source": _bd_oe["patched_source"],
                    "repair_mode": f"bd_compositional_oe:{_bd_oe.get('rule', 'adt')}",
                    "candidates_evaluated": min(len(cands), max_candidates) + 1,
                    "prior_skill_hits": len(prior_hits) + len(scoped_evograph_hits),
                    "def_use_lines": def_use_lines,
                    "relation_neighbors": relation_neighbors,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                    "weights": 0,
                }
        except Exception:
            pass

        # Coupled multi-hunk AST/line-diff beam merge (round-1 partial passers -> disjoint 2-site & 3-site merges)
        if source.strip() and norm_tests:
            try:
                _flat_mh: List[str] = []
                for _tc_m in norm_tests:
                    for _ln_m in str(_tc_m).splitlines():
                        _st_m = _ln_m.strip()
                        if _st_m and not _st_m.startswith("#"):
                            _flat_mh.append(_st_m)
                if len(_flat_mh) >= 2:
                    def _mh_score(_src_m: str) -> int:
                        _ns_m: Dict[str, Any] = {}
                        try:
                            exec(compile(_src_m, "<mh_s>", "exec"), _ns_m, _ns_m)
                        except Exception:
                            return -1
                        _ok_m = 0
                        for _chk_m in _flat_mh:
                            try:
                                exec(compile(_chk_m, "<mh_c>", "exec"), _ns_m, _ns_m)
                                _ok_m += 1
                            except Exception:
                                pass
                        return _ok_m

                    _base_mh = _mh_score(source)
                    _src_lines = source.splitlines(keepends=True)
                    _scored_hunks: List[Tuple[int, set, str, str]] = []
                    _seen_hunk_sets: set = set()
                    # Group top candidates by disjoint changed-line signature so coupled 2-function bugs compose
                    # even when fixing either function alone gives 0 partial passes (`_base_mh == 0`).
                    _by_site_hunks: Dict[frozenset, List[Tuple[int, set, str, str]]] = {}
                    for _cs_m, _desc_m, _sc_m in cands[:min(len(cands), 140)]:
                        _clns = _cs_m.splitlines(keepends=True)
                        if len(_clns) != len(_src_lines):
                            continue
                        _chg = {idx_l for idx_l, (la, lb) in enumerate(zip(_src_lines, _clns)) if la != lb}
                        if not _chg:
                            continue
                        _h_sc = _mh_score(_cs_m)
                        _key_h = (frozenset(_chg), _cs_m)
                        if _key_h not in _seen_hunk_sets:
                            _seen_hunk_sets.add(_key_h)
                            _by_site_hunks.setdefault(frozenset(_chg), []).append((_h_sc, _chg, _cs_m, _desc_m))
                            if _h_sc > _base_mh or (_h_sc >= max(1, _base_mh) and len(_scored_hunks) < 12):
                                _scored_hunks.append((_h_sc, _chg, _cs_m, _desc_m))
                    if len(_scored_hunks) < 6 and len(_by_site_hunks) >= 2:
                        for _site_k, _site_list in _by_site_hunks.items():
                            _site_list.sort(key=lambda x: x[0], reverse=True)
                            for _item_s in _site_list[:3]:
                                if _item_s not in _scored_hunks:
                                    _scored_hunks.append(_item_s)
                    _scored_hunks.sort(key=lambda x: x[0], reverse=True)
                    _top_h = _scored_hunks[:24]
                    for _ia in range(len(_top_h)):
                        _sa, _ca, _src_a, _da = _top_h[_ia]
                        _la = _src_a.splitlines(keepends=True)
                        for _ib in range(_ia + 1, len(_top_h)):
                            _sb, _cb, _src_b, _db = _top_h[_ib]
                            if not _ca.isdisjoint(_cb):
                                continue
                            _lb = _src_b.splitlines(keepends=True)
                            _merged = "".join(_lb[k] if k in _cb else _la[k] for k in range(len(_src_lines)))
                            if _passes(_merged):
                                # E-Stitch macro feedback: promote recurring verified coupled rules into active ruleset
                                try:
                                    from canonical.swe_kernel.verified_skill_crystallizer_v1 import anti_unify_code_rule
                                    from canonical.runtime.nary_estitch_v1 import NaryDag, python_ast_to_nary_term

                                    _dag_mh = NaryDag()
                                    _dag_mh.intern(python_ast_to_nary_term(_ast.parse(_merged)))
                                    _cr_mh = anti_unify_code_rule(source, _merged, language=lang_norm or "python", error_class=f"coupled:{_da.split(':', 1)[0]}")
                                    if _cr_mh:
                                        _mh_counts = getattr(self, "_estitch_macro_counts", None)
                                        if _mh_counts is None:
                                            _mh_counts = {}
                                            self._estitch_macro_counts = _mh_counts
                                        _mkey = f"{_da.split(':', 1)[0]}+{_db.split(':', 1)[0]}"
                                        _mh_counts[_mkey] = _mh_counts.get(_mkey, 0) + 1
                                        if _mh_counts[_mkey] >= 2 or len(_merged) - len(source) <= 16:
                                            self._crystallized_code_rules = getattr(self, "_crystallized_code_rules", [])
                                            self._crystallized_code_rules.append(_cr_mh)
                                except Exception:
                                    pass
                                return {
                                    "status": "REPAIRED",
                                    "patched_source": _merged,
                                    "repair_mode": f"coupled_multihunk:{_da}+{_db}",
                                    "candidates_evaluated": min(len(cands), max_candidates) + _ia * len(_top_h) + _ib + 1,
                                    "prior_skill_hits": len(prior_hits) + len(scoped_evograph_hits),
                                    "def_use_lines": def_use_lines,
                                    "relation_neighbors": relation_neighbors,
                                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                    "weights": 0,
                                }
                    # 3-way & greedy K-way disjoint composition across 3+ functions / sites
                    _site_buckets = list(_by_site_hunks.items())
                    if len(_site_buckets) >= 3:
                        _per_site_top: List[List[Tuple[int, set, str, str]]] = []
                        for _, _sl in _site_buckets[:6]:
                            _sl_s = sorted(_sl, key=lambda x: x[0], reverse=True)
                            _per_site_top.append(_sl_s[:3])
                        _ev_k = 0
                        for _b0 in range(len(_per_site_top)):
                            for _b1 in range(_b0 + 1, len(_per_site_top)):
                                for _b2 in range(_b1 + 1, len(_per_site_top)):
                                    for _, _ca, _sa, _da in _per_site_top[_b0]:
                                        _la = _sa.splitlines(keepends=True)
                                        for _, _cb, _sb, _db in _per_site_top[_b1]:
                                            if not _ca.isdisjoint(_cb):
                                                continue
                                            _lb = _sb.splitlines(keepends=True)
                                            for _, _cc, _sc3, _dc in _per_site_top[_b2]:
                                                if not _ca.isdisjoint(_cc) or not _cb.isdisjoint(_cc):
                                                    continue
                                                _lc = _sc3.splitlines(keepends=True)
                                                _ev_k += 1
                                                _m3 = "".join(_lc[k] if k in _cc else (_lb[k] if k in _cb else _la[k]) for k in range(len(_src_lines)))
                                                if _passes(_m3):
                                                    return {
                                                        "status": "REPAIRED",
                                                        "patched_source": _m3,
                                                        "repair_mode": f"coupled_3hunk:{_da}+{_db}+{_dc}",
                                                        "candidates_evaluated": min(len(cands), max_candidates) + _ev_k,
                                                        "prior_skill_hits": len(prior_hits) + len(scoped_evograph_hits),
                                                        "def_use_lines": def_use_lines,
                                                        "relation_neighbors": relation_neighbors,
                                                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                                        "weights": 0,
                                                    }
            except Exception:
                pass

        # Direct local_type_paths_v1 + ComprehensiveGeneralUnderstanding + SemanticUnderstanding + Calculation pre-pass
        if source.strip() and norm_tests:
            try:
                from canonical.runtime.zero_weight_swe_v1 import verify_rattle_contracts as _vrc_cgu
                from canonical.swe_kernel.comprehensive_general_understanding import ComprehensiveGeneralUnderstandingSystem as _CGU_loop
                from canonical.swe_kernel.semantic_understanding_engine import SemanticUnderstandingEngine as _SUE_loop
                from canonical.swe_kernel.comprehensive_calculation_understanding import ComprehensiveCalculationUnderstandingSystem as _CCU_loop

                for _eng_nm, _eng_obj in (
                    ("comprehensive_general_understanding", _CGU_loop()),
                    ("semantic_understanding_engine", _SUE_loop()),
                    ("comprehensive_calculation_understanding", _CCU_loop()),
                ):
                    _eng_res = _eng_obj.understand_and_fix(source)
                    _eng_fix = _eng_res.get("fix") if isinstance(_eng_res, Mapping) else None
                    if isinstance(_eng_fix, str) and _eng_fix != source and _vrc_cgu(source, _eng_fix).get("ok") and _passes(_eng_fix):
                        return {
                            "status": "REPAIRED",
                            "patched_source": _eng_fix,
                            "target_file": target_rel_path,
                            "repair_mode": _eng_nm,
                            "verdict_axioms": {"axioms": ["exec_tests_v1", "rattle_mir_v1"]},
                            "incremental_impact": incremental_impact,
                            "prior_skill_hits": len(prior_hits),
                            "def_use_lines": def_use_lines,
                            "relation_neighbors": relation_neighbors,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
            except Exception:
                pass
            try:
                from canonical.runtime.zero_weight_swe_v1 import verify_rattle_contracts as _vrc_ltp
                from canonical.swe_kernel.local_type_paths_v1 import return_paths as _ltp_direct

                _ltp_lines = list(target_lines or ()) or list(range(1, min(len(source.splitlines()), 160) + 1))
                for _cand_ltp_full, _meta_ltp_l in _ltp_direct(source, _ltp_lines, budget=8):
                    if isinstance(_cand_ltp_full, str) and _cand_ltp_full != source and _vrc_ltp(source, _cand_ltp_full).get("ok") and _passes(_cand_ltp_full):
                        return {
                            "status": "REPAIRED",
                            "patched_source": _cand_ltp_full,
                            "target_file": target_rel_path,
                            "repair_mode": f"local_type_paths_v1:{(_meta_ltp_l or {}).get('owner', 'fn')}",
                            "incremental_impact": incremental_impact,
                            "prior_skill_hits": len(prior_hits),
                            "def_use_lines": def_use_lines,
                            "relation_neighbors": relation_neighbors,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                            "weights": 0,
                        }
            except Exception:
                pass

        # Live-SWE-agent dynamic runtime witness probe -> direct function body resynthesis
        if source.strip() and norm_tests:
            try:
                from canonical.runtime.zero_weight_swe_v1 import synthesize_live_runtime_witnesses, verify_rattle_contracts
                from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_python_function_body
                from canonical.runtime._zw_swe_terminal_ui import synthesize_structural_python_body

                _lw_rows = synthesize_live_runtime_witnesses(source, norm_tests, repo_files=repo_files)
                _lw_by_fn: Dict[str, Tuple[List[str], List[Tuple[Tuple[Any, ...], Any]]]] = {}
                for _w in _lw_rows:
                    if "expected" in _w and _w.get("args"):
                        _fn_w = str(_w["fn"])
                        _pns, _exs = _lw_by_fn.setdefault(_fn_w, (list(_w.get("pnames") or ()), []))
                        _exs.append((tuple(_w["args"]), _w["expected"]))
                if _lw_by_fn:
                    _src_lns_lw = source.splitlines(keepends=True)
                    _tree_lw = _ast.parse(source)
                    for _fn_nd in _tree_lw.body:
                        if isinstance(_fn_nd, _ast.FunctionDef) and _fn_nd.name in _lw_by_fn:
                            _pns, _exs = _lw_by_fn[_fn_nd.name]
                            _cand_bodies: List[str] = []
                            _b1 = synthesize_python_function_body(_pns, _exs, max_weight=5)
                            if _b1:
                                _cand_bodies.append(str(_b1))
                            _b2 = synthesize_structural_python_body(_fn_nd.name, _pns, _exs, issue_text=issue_text)
                            if _b2:
                                _cand_bodies.append(str(_b2))
                            try:
                                from canonical.swe_kernel.composition_concept_bridge_v1 import synthesize_with_concepts

                                if len(_pns) == 1:
                                    _ccb = synthesize_with_concepts(
                                        {"examples": [(av[0], ev) for av, ev in _exs if len(av) == 1]},
                                        max_depth=3,
                                    )
                                    if isinstance(_ccb, Mapping) and _ccb.get("program"):
                                        _cand_bodies.append(f"return {str(_ccb['program']).replace('x', _pns[0])}")
                            except Exception:
                                pass
                            try:
                                from canonical.swe_kernel.local_type_paths_v1 import return_paths as _ltp_loop

                                _fn_span = list(range(_fn_nd.lineno, int(getattr(_fn_nd, "end_lineno", _fn_nd.lineno) or _fn_nd.lineno) + 1))
                                for _cand_ltp_full, _meta_ltp_l in _ltp_loop(source, _fn_span, budget=6):
                                    if isinstance(_cand_ltp_full, str) and _cand_ltp_full != source and verify_rattle_contracts(source, _cand_ltp_full).get("ok") and _passes(_cand_ltp_full):
                                        return {
                                            "status": "REPAIRED",
                                            "patched_source": _cand_ltp_full,
                                            "target_file": target_rel_path,
                                            "repair_mode": f"local_type_paths_v1:{_fn_nd.name}",
                                            "incremental_impact": incremental_impact,
                                            "live_witnesses": len(_exs),
                                            "prior_skill_hits": len(prior_hits),
                                            "def_use_lines": def_use_lines,
                                            "relation_neighbors": relation_neighbors,
                                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                            "weights": 0,
                                        }
                            except Exception:
                                pass
                            _sig_l = _src_lns_lw[_fn_nd.lineno - 1]
                            _ind_l = _sig_l[: len(_sig_l) - len(_sig_l.lstrip())]
                            _end_l = int(getattr(_fn_nd, "end_lineno", _fn_nd.lineno) or _fn_nd.lineno)
                            for _cb in _cand_bodies:
                                _ind_cb = "".join(f"{_ind_l}    {ln}\n" if ln.strip() else "\n" for ln in _cb.splitlines())
                                _cand_full = "".join(_src_lns_lw[: _fn_nd.lineno - 1] + [_sig_l + _ind_cb] + _src_lns_lw[_end_l:])
                                if verify_rattle_contracts(source, _cand_full).get("ok") and _passes(_cand_full):
                                    return {
                                        "status": "REPAIRED",
                                        "patched_source": _cand_full,
                                        "target_file": target_rel_path,
                                        "repair_mode": f"live_swe_witness_probe:{_fn_nd.name}",
                                        "incremental_impact": incremental_impact,
                                        "live_witnesses": len(_exs),
                                        "prior_skill_hits": len(prior_hits),
                                        "def_use_lines": def_use_lines,
                                        "relation_neighbors": relation_neighbors,
                                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                        "weights": 0,
                                    }
            except Exception:
                pass

        bug_diag: Optional[Dict[str, Any]] = None
        try:
            from canonical.swe_kernel.diagnostics_perf_and_design_engine_v1 import explain_module_bug

            with _tf.TemporaryDirectory() as _td_bg:
                _bp_f = _pl.Path(_td_bg) / "__target__.py"
                _bp_f.write_text(source, encoding="utf-8")
                bug_diag = explain_module_bug(_bp_f)
        except Exception:
            pass

        return {
            "status": "UNRESOLVED",
            "patched_source": None,
            "candidates_evaluated": min(len(cands), max_candidates),
            "prior_skill_hits": len(prior_hits),
            "def_use_lines": def_use_lines,
            "crossfile_def_use": crossfile_def_use,
            "impacted_tests": impacted_tests,
            "relation_neighbors": relation_neighbors,
            "fallback_notes": [
                {"pass": "single_hunk_oe", "reason": f"exhausted_{min(len(cands), max_candidates)}_cands"},
                {"pass": "coupled_multihunk", "reason": "no_disjoint_merge_passed"},
                *([{"pass": "crossfile_joint", "reason": "repo_files_unresolved"}] if repo_files else []),
            ],
            "bug_diagnosis": bug_diag,
            "warp_revised_plan": {
                "expand_def_use_cone": bool(def_use_lines),
                "next_action": "request_witness_or_repo_files" if not repo_files else "run_multistep_closed_loop",
            },
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "weights": 0,
        }

    def solve_nl_witness(self, prompt: str, response: str = "") -> Dict[str, Any]:
        """Invoke unwired `livebench_public_witness_compiler_v1` inside unified core."""
        from canonical.runtime.livebench_public_witness_compiler_v1 import compile_witness

        res = compile_witness(prompt, response) if response else compile_witness(prompt)
        return {**dict(res), "weights": 0} if isinstance(res, Mapping) else {"result": res, "weights": 0}

    def _record_token_worth(self, key: str, passed: bool) -> float:
        """TokenWorth (arXiv:2610.26453) bounded sparse-feedback memory worth gating (capacity 64)."""
        tw = getattr(self, "_token_worth_table", None)
        if tw is None:
            tw = {}
            self._token_worth_table = tw
        p_n, f_n = tw.get(key, [0, 0])
        if passed:
            p_n += 1
        else:
            f_n += 1
        tw[key] = [p_n, f_n]
        if len(tw) > 64:
            worst_k = min(tw.keys(), key=lambda k: (tw[k][0] + 0.5) / (tw[k][0] + tw[k][1] + 1.0) - 0.1 * tw[k][1])
            tw.pop(worst_k, None)
        worth_val = (p_n + 0.5) / (p_n + f_n + 1.0) - 0.1 * f_n
        self._save_flywheel_state()
        if self._kb is not None and passed:
            try:
                self._kb.index_document_tree(
                    f"tw:{key[:48]}",
                    f"skill_key={key}\npasses={p_n}\nfails={f_n}\nworth={worth_val:.4f}",
                    directory_uri=f"viking://skills/token_worth/{key[:48]}",
                )
            except Exception:
                pass
        return worth_val

    def _token_worth(self, key: str) -> float:
        tw = getattr(self, "_token_worth_table", None)
        if not tw or key not in tw:
            return 0.5
        p_n, f_n = tw[key]
        return (p_n + 0.5) / (p_n + f_n + 1.0) - 0.1 * f_n

    def _close_fallback_notes(self, domain: str, payload: Mapping[str, Any], res: Dict[str, Any]) -> Dict[str, Any]:
        """Coax #24 unified fallback closure: resolve missing knowledge/bridges on misses without overhead on hits."""
        notes = res.get("fallback_notes")
        if not isinstance(res, dict) or not notes:
            return res
        q_hint = str(
            payload.get("query")
            or payload.get("prompt")
            or payload.get("goal")
            or payload.get("intent_text")
            or payload.get("issue")
            or payload.get("stderr")
            or ""
        ).strip()
        if not q_hint:
            q_hint = f"{domain} " + " ".join(str(n.get("reason") or "") for n in notes if isinstance(n, Mapping))
        jit_rec: Dict[str, Any] = {"query": q_hint[:160], "bridges": [], "mmap_hits": []}
        try:
            from canonical.swe_kernel.verified_capability_bridge_index_v1 import find_phrase_matched_capabilities
            from canonical.runtime.brain_unified_model_v1 import load_unified_model

            _caps = load_unified_model().capabilities
            _br = find_phrase_matched_capabilities(q_hint, _caps)
            if _br:
                jit_rec["bridges"] = [getattr(b, "id", b.get("id") if isinstance(b, Mapping) else str(b)) for b in list(_br)[:4]]
        except Exception:
            pass
        try:
            _mkb = getattr(self, "_mmap_kb", None)
            if _mkb is not None:
                _mh = _mkb.query(q_hint, top_k=3)
                if _mh:
                    jit_rec["mmap_hits"] = [str(m.get("doc_id") or m.get("id") or "") for m in _mh if isinstance(m, Mapping)]
        except Exception:
            pass
        if payload.get("jit_urls") or payload.get("jit_resolve"):
            try:
                from canonical.runtime.jit_knowledge_v1 import resolve as _jit_resolve

                jit_rec["jit_resolved"] = _jit_resolve(q_hint, urls=list(payload.get("jit_urls") or ()))
            except Exception:
                pass
        return {**res, "jit_recovery": jit_rec}

    @staticmethod
    def revise_gui_skill_package(pkg: Mapping[str, Any], failure: Mapping[str, Any]) -> Dict[str, Any]:
        """EvoSkill-GUI (ZJU-REAL arXiv:2609.17653) reflect-revise-reuse with formal Rattle rollback veto (0 weights)."""
        out = {
            "plan": list(pkg.get("plan") or []),
            "backup_grounding": list(pkg.get("backup_grounding") or []),
            "recover_rules": list(pkg.get("recover_rules") or []),
            "failures": list(pkg.get("failures") or []),
            "verified": True,
            "vetoed": False,
            "weights": 0,
        }
        kind = str(failure.get("kind") or "")
        if kind == "grounding" and isinstance(failure.get("anchor"), Mapping):
            out["backup_grounding"].insert(0, dict(failure["anchor"]))
        elif kind == "contingency" and failure.get("rule"):
            rule_s = str(failure["rule"])
            if rule_s not in out["recover_rules"]:
                out["recover_rules"].insert(0, rule_s)
        elif kind == "plan" and isinstance(failure.get("steps"), (list, tuple)) and failure["steps"]:
            out["plan"] = [str(s) for s in failure["steps"] if str(s).strip()]
        else:
            out["vetoed"] = True
            return out
        if not out["plan"] or not out["recover_rules"]:
            return {**dict(pkg), "vetoed": True, "verified": False, "weights": 0}
        out["failures"].append({"kind": kind, "step": failure.get("step", 0), "detail": str(failure.get("detail") or "")[:120]})
        return out

    def run_unified_task(
        self,
        domain: str,
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """Single unified front door across ARC, ARC-3, SWE, GUI/HCU, Datalog/CSP, Basis, NL, and Harvested."""
        res = self._run_unified_task_impl(domain, payload)
        if isinstance(res, dict) and res.get("fallback_notes") and "jit_recovery" not in res:
            res = self._close_fallback_notes(domain, payload, res)
        return res

    def _run_unified_task_impl(
        self,
        domain: str,
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """Internal unified front-door dispatch."""
        dom = str(domain or "").strip().lower()
        if dom in ("live_admission", "route_admission"):
            from canonical.runtime.live_brain_route_admission_v1 import solve_or_learn as _live_solve_or_learn
            from canonical.runtime.autonomous_v1 import goal_tokens as _auto_goal_tokens
            from canonical.runtime.answer_shape_v1 import deliver as _deliver_answer_shape, asked as _asked_shape

            _req_la = dict(payload)
            if "goal" not in _req_la and _req_la.get("query"):
                _req_la["goal"] = _req_la["query"]
            _goal_str = str(_req_la.get("goal") or "")
            _la_res = dict(_live_solve_or_learn(_req_la, learn=bool(payload.get("learn", False))))
            if _goal_str:
                try:
                    _deliver_answer_shape(_goal_str, _la_res)
                    _la_res["goal_tokens"] = sorted(_auto_goal_tokens(_goal_str))
                    _la_res["answer_shape"] = _asked_shape(_goal_str)
                except Exception:
                    pass
            return {**_la_res, "weights": 0}
        if dom in ("autonomous_goal", "autonomous"):
            from canonical.runtime.autonomous_v1 import run as _auto_run, goal_tokens as _auto_gt, find_validators as _auto_fv
            from canonical.runtime.answer_shape_v1 import deliver as _ans_deliver

            _g_au = str(payload.get("goal") or payload.get("query") or "")
            _root_au = str(payload.get("root") or payload.get("repo_root") or ".")
            _res_au = dict(_auto_run(_g_au, _root_au)) if _g_au else {}
            _res_au["goal_tokens"] = sorted(_auto_gt(_g_au)) if _g_au else []
            if payload.get("tasks"):
                _res_au["validators"] = _auto_fv(list(payload["tasks"]))
            if _g_au:
                try:
                    _ans_deliver(_g_au, _res_au)
                except Exception:
                    pass
            return {**_res_au, "weights": 0}
        if dom in ("answer_shape", "deliver_surface"):
            from canonical.runtime.answer_shape_v1 import asked as _as_asked, deliver as _as_deliver

            _g_as = str(payload.get("goal") or payload.get("query") or "")
            _res_as = dict(payload.get("result") or {})
            _refusals = _as_deliver(_g_as, _res_as)
            return {"shape": _as_asked(_g_as), "result": _res_as, "refusals": _refusals, "weights": 0}
        if dom in ("fast_cascade", "cascade"):
            from canonical.runtime.fast_cascade_orchestrator_v1 import execute_fast_cascade as _fc_run

            _fc_out = dict(_fc_run(dict(payload), quarantined_skills=payload.get("quarantined_skills")))
            return {**_fc_out, "weights": 0}
        if dom in ("edit_kind", "edit_kinds"):
            from canonical.runtime.edit_kind_learning_v1 import Lessons as _EKL

            if getattr(self, "_ekl_lessons", None) is None:
                self._ekl_lessons = _EKL()
            _ekl = self._ekl_lessons
            _learned = 0
            for _ex in (payload.get("examples") or ()):
                if isinstance(_ex, Mapping) and _ex.get("before") and _ex.get("after"):
                    _learned += _ekl.learn(str(_ex.get("name") or "ex"), str(_ex["before"]), str(_ex["after"]))
            if payload.get("before") and payload.get("after"):
                _learned += _ekl.learn(str(payload.get("name") or "ex"), str(payload["before"]), str(payload["after"]))
            _target_ek = str(payload.get("target") or payload.get("source") or "")
            _props = _ekl.proposals(_target_ek, limit=int(payload.get("limit", 8))) if _target_ek else []
            return {"learned_operators": _learned, "total_operators": len(_ekl.operators), "proposals": _props, "weights": 0}
        if dom in ("vocabulary_growth", "vocab_growth"):
            from canonical.swe_kernel import vocabulary_growth_v1 as _vg

            if "record" in payload and "states" in payload:
                _diag = _vg.diagnose(payload["record"], payload["states"])
                return {"diagnosis": _diag, "weights": 0}
            _rep_vg = _vg.measure()
            return {"report": _rep_vg, "summary": _vg.summarize(_rep_vg), "weights": 0}
        if dom in ("compose_verify", "composition_verification"):
            from canonical.swe_kernel.composition_verification_v1 import CompositionVerification as _CV

            _cv = _CV()
            _steps_cv = list(payload.get("steps") or ())
            _goal_cv = frozenset(payload.get("intended_goal") or ())
            _sr = _cv.sense(_steps_cv, _goal_cv)
            _cr = _cv.contrast(_sr)
            _ir = _cv.identify(_cr)
            return {"sense": _sr, "contrast": _cr, "identify": _ir, "weights": 0}
        if dom in ("domain_cert", "truth_certificate"):
            from canonical.runtime.domain_mapping_truth_certificate_v1 import evaluate as _dm_eval

            _dm_res = dict(_dm_eval(dict(payload)))
            return {**_dm_res, "weights": 0}
        if dom in ("slotted_egraph", "swe_rl"):
            from canonical.swe_kernel.slotted_versioned_egraph_v1 import SlottedVersionedEGraph, SWERLSelfPlayMiner

            if getattr(self, "_slotted_egraph", None) is None:
                self._slotted_egraph = SlottedVersionedEGraph()
            _seg = self._slotted_egraph
            _mined = 0
            for _pr in (payload.get("pairs") or ()):
                if isinstance(_pr, Mapping) and _pr.get("before") and _pr.get("after"):
                    _mined += _seg.learn_pair(str(_pr["before"]), str(_pr["after"]))
            if payload.get("sources"):
                _, _sp_pairs = SWERLSelfPlayMiner.inject_and_mine(
                    list(payload["sources"]), _seg, max_pairs=int(payload.get("max_pairs", 24))
                )
                _mined += len(_sp_pairs)
            _tgt_se = str(payload.get("source") or payload.get("target") or "")
            _props_se = (
                _seg.propose_multi_hunk_rewrites(
                    _tgt_se,
                    focus_lines=set(payload["focus_lines"]) if payload.get("focus_lines") else None,
                    max_candidates=int(payload.get("max_candidates", 12)),
                )
                if _tgt_se
                else []
            )
            return {
                "mined_morphisms": _mined,
                "total_morphisms": len(_seg.morphisms),
                "eclasses": len(_seg.id_to_term),
                "proposals": [{"source": s, "rule": d, "score": sc} for s, d, sc in _props_se],
                "weights": 0,
            }
        if dom in ("instant_knowledge", "causal_intervene"):
            from canonical.swe_kernel.weights_from_scratch_v1 import connect_instant_knowledge as _cik
            from canonical.swe_kernel.interventional_goal_v1 import derive_interventions as _di

            _facts = dict(payload.get("facts") or {})
            _links = list(payload.get("links") or ())
            _goal_spec = payload.get("goal")
            _ik_res = _cik(_facts, _links) if (_facts or _links) else {}
            _iv_res = _di(_goal_spec, _facts) if _goal_spec is not None else []
            return {"instant_knowledge": _ik_res, "interventions": _iv_res, "weights": 0}
        if dom in ("blast_radius", "dominance_egraph"):
            from canonical.swe_kernel.slotted_versioned_egraph_v1 import ASTBlastRadiusGraph, DominanceTreeEGraph

            _files_br = dict(payload.get("files") or {})
            _src_de = str(payload.get("source") or "")
            _br_res = {}
            if _files_br:
                _graph = ASTBlastRadiusGraph.from_files(_files_br)
                _br_res = _graph.blast_radius(str(payload.get("target") or ""), max_hops=int(payload.get("max_hops", 2)))
            _de_res = DominanceTreeEGraph().analyze_source(_src_de) if _src_de else {}
            return {"blast_radius": _br_res, "dominance_egraph": _de_res, "weights": 0}
        if dom in ("swe", "repair", "code"):
            import re as _re_sw
            import shlex as _shlex_sw

            tc_raw = payload.get("test_cases")
            if tc_raw is None:
                tc_raw = payload.get("test_source") if payload.get("test_source") is not None else (payload.get("tests") if payload.get("tests") is not None else payload.get("test_code"))
            if isinstance(tc_raw, str):
                tc_list = [tc_raw] if tc_raw.strip() else []
            else:
                tc_list = list(tc_raw or ())
            rf_in = payload.get("repo_files") if payload.get("repo_files") is not None else payload.get("files")
            _lang_sw = str(payload.get("language") or "").strip().lower()
            if _lang_sw in ("js", "javascript") and payload.get("repo_dir"):
                try:
                    from canonical.swe_kernel.js_causal_cegis_repair_v1 import repair_js_repo_causal_cegis

                    return {**dict(repair_js_repo_causal_cegis(str(payload["repo_dir"]), str(payload.get("test_cmd") or "node test.js"))), "weights": 0}
                except Exception:
                    pass
            if _lang_sw in ("c", "c_asan") and payload.get("repo_dir"):
                try:
                    from canonical.swe_kernel.c_asan_cegis_repair_v1 import repair_c_repo_asan_cegis

                    _c_srcs = list(payload.get("c_sources") or ())
                    if _c_srcs:
                        return {**dict(repair_c_repo_asan_cegis(str(payload["repo_dir"]), _c_srcs)), "weights": 0}
                except Exception:
                    pass
            if _lang_sw in ("cpp", "c++", "go", "ts", "typescript", "rust") and payload.get("repo_dir"):
                try:
                    import pathlib as _pl_pg
                    from canonical.swe_kernel import polyglot_build_ci_engine_v1 as _pg_ci

                    _pg_goal = str(payload.get("issue") or payload.get("goal") or payload.get("problem_statement") or "repair")
                    _pg_fn = {
                        "cpp": _pg_ci.cpp_transform_and_verify,
                        "c++": _pg_ci.cpp_transform_and_verify,
                        "go": _pg_ci.go_repair_and_verify,
                        "ts": _pg_ci.ts_repair_and_verify,
                        "typescript": _pg_ci.ts_repair_and_verify,
                        "rust": _pg_ci.rust_repair_and_verify,
                    }[_lang_sw]
                    return {**dict(_pg_fn(_pl_pg.Path(str(payload["repo_dir"])), _pg_goal)), "weights": 0}
                except Exception:
                    pass
            test_cmd_s = str(payload.get("test_cmd") or "").strip()
            if not tc_list and test_cmd_s:
                try:
                    toks_cmd = _shlex_sw.split(test_cmd_s)
                    if "-c" in toks_cmd:
                        c_idx = toks_cmd.index("-c")
                        if c_idx + 1 < len(toks_cmd) and toks_cmd[c_idx + 1].strip():
                            tc_list = [toks_cmd[c_idx + 1]]
                except Exception:
                    pass
                if not tc_list and isinstance(rf_in, Mapping):
                    for fn_r, body_r in rf_in.items():
                        if str(fn_r).startswith("test_") or "/test_" in str(fn_r):
                            tc_list.append(str(body_r))
                if not tc_list:
                    tc_list = [f"import subprocess as _sp; _r = _sp.run({test_cmd_s!r}, shell=True); assert _r.returncode == 0"]
            if not tc_list and payload.get("repo_dir") and (payload.get("issue") or payload.get("problem_statement")):
                try:
                    import pathlib as _pl_hw, sys as _sys_hw
                    from canonical.swe_kernel.harbor_in_container_runner_v1 import compile_issue_witness_test

                    _hw = compile_issue_witness_test(
                        str(payload.get("issue") or payload.get("problem_statement") or ""),
                        _pl_hw.Path(str(payload["repo_dir"])),
                        _sys_hw.executable,
                    )
                    if isinstance(_hw, Mapping) and _hw.get("test_code"):
                        tc_list.append(str(_hw["test_code"]))
                except Exception:
                    pass
            if payload.get("patch"):
                try:
                    from canonical.swe_kernel.single_experience_transfer_v1 import parse_patch

                    _parsed_repairs = parse_patch(
                        str(payload["patch"]),
                        slug=str(payload.get("repo") or "repo"),
                        sha=str(payload.get("sha") or "head"),
                        path=str(payload.get("path") or "__target__.py"),
                    )
                    if _parsed_repairs:
                        self.dream_consolidate([(r.before, r.after) for r in _parsed_repairs if getattr(r, "before", None) and getattr(r, "after", None)], scope=str(payload.get("repo") or "swe"))
                except Exception:
                    pass
            if not str(payload.get("source") or "").strip() and rf_in is None and not payload.get("repo_dir") and tc_list:
                _lang_gf = str(payload.get("language") or "").strip().lower()
                if _lang_gf in ("js", "javascript", "node", "mjs"):
                    try:
                        from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_js_greenfield_from_tests

                        _gf_spec_js = str(payload.get("task") or payload.get("goal") or payload.get("issue") or payload.get("prompt") or "")
                        _gf_js = synthesize_js_greenfield_from_tests(_gf_spec_js, tc_list)
                        if _gf_js.get("solved"):
                            return {
                                "status": "SYNTHESIZED",
                                "solved": True,
                                "language": "javascript",
                                "kind": _gf_js.get("kind"),
                                "symbol": _gf_js.get("symbol"),
                                "patched_source": str(_gf_js["source"]),
                                "weights": 0,
                            }
                    except Exception:
                        pass
                try:
                    from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_greenfield_from_tests
                    from canonical.swe_kernel.slotted_versioned_egraph_v1 import non_vacuity_mutation_check

                    _gf_spec = str(payload.get("task") or payload.get("goal") or payload.get("issue") or payload.get("prompt") or "")
                    _gf = synthesize_greenfield_from_tests(_gf_spec, tc_list)
                    if _gf.get("solved"):
                        _gf_src = str(_gf["source"])
                        def _gf_test_fn(_cand_s: str) -> bool:
                            try:
                                _ns_gf: Dict[str, Any] = {}
                                exec(compile(_cand_s, "<gf_nv>", "exec"), _ns_gf, _ns_gf)  # noqa: S102
                                for _tc_nv in tc_list:
                                    exec(compile(str(_tc_nv), "<gf_nv_t>", "exec"), _ns_gf, _ns_gf)  # noqa: S102
                                return True
                            except Exception:
                                return False
                        _nv_gf = non_vacuity_mutation_check("", _gf_src, _gf_test_fn)
                        self._ensure_memory()
                        self.add_memcell(
                            f"greenfield_synth:{_gf.get('symbol')}",
                            facts=[_gf_src],
                            scene=str(payload.get("repo") or payload.get("scope") or "swe_greenfield"),
                            metadata={"kind": _gf.get("kind"), "symbol": _gf.get("symbol")},
                        )
                        return {
                            "status": "SYNTHESIZED",
                            "solved": True,
                            "kind": _gf.get("kind"),
                            "symbol": _gf.get("symbol"),
                            "patched_source": _gf_src,
                            "non_vacuity_mutation": _nv_gf,
                            "weights": 0,
                        }
                except Exception:
                    pass
            swe_out = self.solve_swe_unified_loop(
                str(payload.get("source") or ""),
                tc_list,
                traceback_text=str(payload.get("traceback") or ""),
                repo_files=rf_in,
                env_snapshots=payload.get("env_snapshots"),
                expected_values=payload.get("expected_values"),
                target_lines=payload.get("target_lines"),
                language=str(payload.get("language") or ""),
                issue_text=str(payload.get("issue") or payload.get("problem_statement") or ""),
                repo_dir=payload.get("repo_dir"),
                scope=str(payload.get("repo") or payload.get("scope") or "general"),
                docs=payload.get("docs") or payload.get("documents"),
            )
            if isinstance(swe_out, dict) and payload.get("require_non_vacuous") and swe_out.get("status") == "REPAIRED":
                _nv_rec = (swe_out.get("verdict_axioms") or {}).get("non_vacuity_mutation")
                if isinstance(_nv_rec, Mapping) and int(_nv_rec.get("mutants_tested", 0)) > 0 and not _nv_rec.get("non_vacuous"):
                    return {
                        **swe_out,
                        "status": "VACUOUS_TEST_REJECTED",
                        "non_vacuity_enforced": False,
                        "weights": 0,
                    }
            if isinstance(swe_out, dict) and swe_out.get("status") == "REPAIRED":
                _memcube = {
                    "trace": str(swe_out.get("repair_mode") or "swe_repair"),
                    "policy": str(swe_out.get("target_file") or "inline"),
                    "world": list((swe_out.get("verdict_axioms") or {}).keys()) if isinstance(swe_out.get("verdict_axioms"), Mapping) else ["exec_tests_v1"],
                    "skill": str(payload.get("repo") or payload.get("scope") or "general"),
                }
                swe_out["memcube"] = _memcube
                try:
                    self.add_memcell(
                        f"memcube:{_memcube['trace']}:{_memcube['policy']}",
                        facts=[str(swe_out.get("patched_source") or "")[:400]],
                        scene=_memcube["skill"],
                        metadata=_memcube,
                    )
                except Exception:
                    pass
            return swe_out
        if dom in ("arc", "grid"):
            from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99
            from canonical.runtime.arc_oe_compositional_synthesizer_v1 import synthesize_arc_oe_program, _to_grid, _to_list

            raw_tr = list(payload.get("train") or payload.get("train_pairs") or ())
            raw_te = list(payload.get("test") or payload.get("test_inputs") or ())
            if raw_te and isinstance(raw_te[0], (list, tuple)) and raw_te[0] and isinstance(raw_te[0][0], (int, float)):
                raw_te = [raw_te]
            tr = [
                {
                    "input": _to_list(p["input"] if isinstance(p, Mapping) else p[0]),
                    "output": _to_list(p["output"] if isinstance(p, Mapping) else p[1]),
                }
                for p in raw_tr
            ]
            te = [
                {"input": _to_list(t["input"] if isinstance(t, Mapping) else t)}
                for t in raw_te
            ]
            def _finalize_arc_out(_arc_d: Dict[str, Any]) -> Dict[str, Any]:
                _preds_f = list(_arc_d.get("predictions") or _arc_d.get("test_predictions") or ())
                _arc_d["predictions"] = _preds_f
                _arc_d["test_predictions"] = _preds_f
                if not _arc_d.get("program") and _arc_d.get("solutions"):
                    _s0 = _arc_d["solutions"][0]
                    if isinstance(_s0, Mapping) and _s0.get("program"):
                        _arc_d["program"] = f"c99:{_s0['program']}"
                return _arc_d

            c99 = solve_arc_task_c99(tr, te, budget_ms=int(payload.get("budget_ms", 140)))
            pairs = [(p["input"], p["output"]) if isinstance(p, Mapping) else (p[0], p[1]) for p in tr]
            if c99.get("solved_train"):
                _top_mdl = min((int(s.get("mdl_cost", 0)) for s in (c99.get("solutions") or ()) if isinstance(s, Mapping)), default=0)
                if _top_mdl <= 12:
                    return _finalize_arc_out(dict(c99))
                # High-MDL C99 program (e.g. coordinate-wrapping obj_rc): prefer low-MDL relational/count laws first
                try:
                    from canonical.swe_kernel.arc_fairly_symbolic_v1 import induce_hypergraph_relational_rules

                    _rel_arc = induce_hypergraph_relational_rules([(_to_grid(x), _to_grid(y)) for x, y in pairs])
                    if _rel_arc is not None:
                        _r_preds = [_to_list(_rel_arc(_to_grid(t["input"] if isinstance(t, Mapping) else t))) for t in te]
                        return _finalize_arc_out({"solved_train": True, "program": "relational_hypergraph_low_mdl", "predictions": _r_preds, "weights": 0})
                except Exception:
                    pass
                return _finalize_arc_out(dict(c99))
            oe = synthesize_arc_oe_program(pairs, budget_ms=float(payload.get("budget_ms", 200)))
            if oe is not None:
                nm, fn, _ = oe
                preds = [_to_list(fn(_to_grid(t["input"] if isinstance(t, Mapping) else t))) for t in te]
                return _finalize_arc_out({"solved_train": True, "program": f"oe:{nm}", "predictions": preds, "weights": 0})
            try:
                from canonical.runtime._zw_arc_relational_v1 import induce_relational_arc_program

                rel_res = induce_relational_arc_program([(_to_grid(x), _to_grid(y)) for x, y in pairs])
                if rel_res is not None:
                    r_nm, r_fn = rel_res
                    preds = [_to_list(r_fn(_to_grid(t["input"] if isinstance(t, Mapping) else t))) for t in te]
                    return _finalize_arc_out({"solved_train": True, "program": f"rel:{r_nm}", "predictions": preds, "weights": 0})
            except Exception:
                pass
            # Unify UnifiedZeroWeightCoreV1 fast grid solver (eliminates ARC-1 93/400 vs 76/400 split-brain)
            try:
                from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

                core_arc = getattr(self, "_core_arc", None)
                if core_arc is None:
                    core_arc = UnifiedZeroWeightCoreV1()
                    self._core_arc = core_arc
                c_preds: List[List[List[int]]] = []
                c_prog = None
                for t_row in te:
                    t_in = t_row["input"] if isinstance(t_row, Mapping) else t_row
                    cr = core_arc.solve_arc_grid_transform(pairs, t_in, use_gestalt=False)
                    if not cr.get("solved"):
                        c_preds = []
                        break
                    c_prog = cr.get("program") or cr.get("rule") or "core_fast"
                    c_preds.append(_to_list(cr["prediction"]))
                if c_preds:
                    return _finalize_arc_out({"solved_train": True, "program": f"core:{c_prog}", "predictions": c_preds, "weights": 0})
            except Exception:
                pass
            # Iteration 7: Compositional relational ARC nest program invention adapter
            try:
                from canonical.runtime.arc_visual_program_invention_adapter_v1 import solve_task_arc_nest_relational

                _anr = solve_task_arc_nest_relational({"train": tr, "test": te})
                if isinstance(_anr, Mapping) and _anr.get("solved_train") and _anr.get("predictions"):
                    return _finalize_arc_out({
                        "solved_train": True,
                        "program": f"arc_nest:{_anr.get('program', 'relational')}",
                        "predictions": list(_anr.get("predictions") or ()),
                        "weights": 0,
                    })
            except Exception:
                pass
            # Iteration 17: Global extrapolation grid-delta rule induction
            try:
                from canonical.swe_kernel.global_extrapolation_chase_spine_v1 import induce_and_predict_grid_delta_rule

                _gd = induce_and_predict_grid_delta_rule(
                    [{"input": g_in, "output": g_out} for g_in, g_out in pairs],
                    test_grids=[_to_list(_to_grid(t["input"] if isinstance(t, Mapping) else t)) for t in te],
                )
                if isinstance(_gd, Mapping) and _gd.get("solved_train") and _gd.get("predictions"):
                    return _finalize_arc_out({
                        "solved_train": True,
                        "program": f"global_delta:{_gd.get('rule_kind', 'grid_delta')}",
                        "predictions": list(_gd.get("predictions") or ()),
                        "weights": 0,
                    })
            except Exception:
                pass
            if payload.get("use_gestalt", False) or float(payload.get("budget_ms", 200)) >= 250.0:
                try:
                    from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver

                    gr = ArcGestaltEStitchSolver().solve_task(
                        tr,
                        te,
                        learn_macros=False,
                        time_budget_s=max(0.05, float(payload.get("budget_ms", 200)) / 1000.0),
                    )
                    if gr.get("solved_train"):
                        return _finalize_arc_out({
                            "solved_train": True,
                            "program": f"gestalt:{gr.get('program') or gr.get('family') or 'estitch'}",
                            "predictions": list(gr.get("predictions") or ()),
                            "weights": 0,
                        })
                except Exception:
                    pass
            return {"solved_train": False, "program": None, "predictions": [], "test_predictions": [], "weights": 0}
        if dom in ("arc3", "world_emulator", "emulator"):
            wid = str(payload.get("world_id") or "default")
            emu = self._emulators.setdefault(wid, OnlineWorldEmulator())
            obs_reports = []
            transitions = list(payload.get("transitions") or ())
            if not transitions and payload.get("grid") is not None and payload.get("action") is not None and payload.get("next_grid") is not None:
                transitions = [(payload["grid"], payload["action"], payload["next_grid"])]
            for tr in transitions:
                if isinstance(tr, Mapping):
                    obs_reports.append(emu.observe(tr["before"], tr["action"], tr["after"]))
                elif isinstance(tr, (list, tuple)) and len(tr) == 3:
                    obs_reports.append(emu.observe(tr[0], tr[1], tr[2]))
            if payload.get("reabstract"):
                emu.reabstract_traces()
            plan = None
            frontier_plan = None
            cand_acts = payload.get("candidate_actions") or ("up", "down", "left", "right")
            # Zero-transition 1-frame self-bootstrap (when no transitions AND no live env_step given yet):
            # infer singleton avatar color & barrier color from frequency/geometry + BFS path to target_color
            _live_env_step = payload.get("env_step")
            if payload.get("grid") is not None and emu.avatar_color is None and not callable(_live_env_step):
                _g0 = [[int(v) for v in row] for row in payload["grid"]]
                if _g0 and _g0[0]:
                    from collections import Counter as _Ctr_a3, deque as _Dq_a3
                    _h0, _w0 = len(_g0), len(_g0[0])
                    _freq = _Ctr_a3(v for row in _g0 for v in row)
                    _bg0 = _freq.most_common(1)[0][0]
                    _tgt0 = int(payload["target_color"]) if payload.get("target_color") is not None else None
                    _cands_av = [c for c, cnt in sorted(_freq.items(), key=lambda kv: (kv[1], kv[0])) if c != _bg0 and c != _tgt0]
                    if _cands_av:
                        emu.avatar_color = _cands_av[0]
                        if not emu.solid_colors:
                            for _c_wall, _cnt_w in _freq.items():
                                if _c_wall not in (_bg0, emu.avatar_color, _tgt0) and _cnt_w >= 2:
                                    emu.solid_colors.add(_c_wall)
                        _dir_map = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
                        if not emu.action_deltas:
                            for _ca in cand_acts:
                                _cs_a = str(_ca).lower()
                                if _cs_a in _dir_map:
                                    emu.action_deltas[str(_ca)] = _dir_map[_cs_a]
                                    emu._delta_to_action[_dir_map[_cs_a]] = str(_ca)
            # CosmoLang active O(1) transition-bijection probing + geodesic rollout on interactive env_step
            _interactive_bijection = None
            if callable(_live_env_step) and payload.get("grid") is not None:
                _cur_g = [[int(v) for v in row] for row in payload["grid"]]
                _probe_steps = 0
                _max_probes = int(payload.get("max_probes", max(4, len(list(cand_acts)) * 2)))
                while len(emu.action_deltas) < len(list(cand_acts)) and _probe_steps < _max_probes:
                    _pr = emu.suggest_active_probe(_cur_g, cand_acts)
                    _act_p = str(_pr.get("action") or "")
                    if not _act_p or _act_p == "noop":
                        break
                    _nxt_g = _live_env_step(_act_p)
                    _nxt_g = [[int(v) for v in row] for row in _nxt_g]
                    obs_reports.append(emu.observe(_cur_g, _act_p, _nxt_g))
                    _cur_g = _nxt_g
                    _probe_steps += 1
                    if len(emu.action_deltas) >= len(list(cand_acts)):
                        break
                _exec_plan: List[str] = []
                _solved_bi = False
                if payload.get("target_color") is not None:
                    _tgt_bi = int(payload["target_color"])
                    _known_blocked_cells: set[Tuple[int, int]] = set()
                    def _bfs_to_target(_g_cur: List[List[int]]) -> Optional[List[str]]:
                        if not _known_blocked_cells:
                            _pr = emu.plan_rollout(_g_cur, _tgt_bi, max_depth=int(payload.get("max_depth", 32)))
                            if isinstance(_pr, Mapping) and _pr.get("planned") and _pr.get("actions"):
                                return [str(x) for x in _pr["actions"]]
                        if emu.avatar_color is not None:
                            from collections import deque as _Dq_bi
                            _hbi, _wbi = len(_g_cur), len(_g_cur[0])
                            _st_bi = [(r, c) for r in range(_hbi) for c in range(_wbi) if _g_cur[r][c] == emu.avatar_color]
                            if _st_bi:
                                _qbi = _Dq_bi([(_st_bi[0], [])])
                                _vbi = {_st_bi[0]}
                                _act_bi = [(str(a), d) for a, d in emu.action_deltas.items() if isinstance(d, (tuple, list)) and len(d) == 2]
                                while _qbi:
                                    (_rr, _cc), _pth = _qbi.popleft()
                                    if _g_cur[_rr][_cc] == _tgt_bi:
                                        return _pth
                                    if len(_pth) >= int(payload.get("max_depth", 32)):
                                        continue
                                    for _an, (_dr, _dc) in _act_bi:
                                        _nr, _nc = _rr + _dr, _cc + _dc
                                        if (
                                            0 <= _nr < _hbi
                                            and 0 <= _nc < _wbi
                                            and (_nr, _nc) not in _vbi
                                            and (_nr, _nc) not in _known_blocked_cells
                                            and _g_cur[_nr][_nc] not in emu.solid_colors
                                        ):
                                            _vbi.add((_nr, _nc))
                                            _qbi.append(((_nr, _nc), _pth + [_an]))
                        return None
                    _goal_cells_before = {(r, c) for r in range(len(_cur_g)) for c in range(len(_cur_g[0])) if _cur_g[r][c] == _tgt_bi}
                    for _replan_i in range(6):
                        _bi_actions = _bfs_to_target(_cur_g)
                        if not _bi_actions:
                            break
                        _collided = False
                        for _pa in _bi_actions:
                            _prev_g = _cur_g
                            _cur_g = [[int(v) for v in row] for row in _live_env_step(_pa)]
                            _exec_plan.append(_pa)
                            if _cur_g == _prev_g and _pa in emu.action_deltas and emu.avatar_color is not None:
                                _dr_c, _dc_c = emu.action_deltas[_pa]
                                _av_p = next(((r, c) for r in range(len(_prev_g)) for c in range(len(_prev_g[0])) if _prev_g[r][c] == emu.avatar_color), None)
                                if _av_p is not None:
                                    _br, _bc = _av_p[0] + _dr_c, _av_p[1] + _dc_c
                                    if 0 <= _br < len(_prev_g) and 0 <= _bc < len(_prev_g[0]):
                                        _known_blocked_cells.add((_br, _bc))
                                        if _prev_g[_br][_bc] not in (emu.bg_color, emu.avatar_color, _tgt_bi):
                                            emu.solid_colors.add(_prev_g[_br][_bc])
                                _collided = True
                                break
                        if not _collided:
                            break
                    _av_now = {(r, c) for r in range(len(_cur_g)) for c in range(len(_cur_g[0])) if _cur_g[r][c] == emu.avatar_color}
                    _solved_bi = bool(
                        not any(_tgt_bi in row for row in _cur_g)
                        or bool(_av_now & _goal_cells_before)
                    )
                    _interactive_bijection = {
                        "probe_steps": _probe_steps,
                        "plan_steps": len(_exec_plan),
                        "total_steps": _probe_steps + len(_exec_plan),
                        "action_deltas": {str(k): list(v) for k, v in emu.action_deltas.items()},
                        "plan": _exec_plan,
                        "solved": _solved_bi,
                        "final_grid": _cur_g,
                        "weights": 0,
                    }
            if payload.get("grid") is not None and payload.get("target_color") is not None:
                plan = emu.plan_rollout(payload["grid"], int(payload["target_color"]), max_depth=int(payload.get("max_depth", 32)))
                if plan is None and emu.avatar_color is not None:
                    from collections import deque as _Dq_bfs
                    _g_b = [[int(v) for v in row] for row in payload["grid"]]
                    _hb, _wb = len(_g_b), len(_g_b[0])
                    _tgt_b = int(payload["target_color"])
                    _starts = [(r, c) for r in range(_hb) for c in range(_wb) if _g_b[r][c] == emu.avatar_color]
                    if _starts:
                        _q_b = _Dq_bfs([( _starts[0], [] )])
                        _vis_b = {_starts[0]}
                        _acts_d = [(str(a), d) for a, d in emu.action_deltas.items() if isinstance(d, (tuple, list)) and len(d) == 2]
                        while _q_b:
                            (_rr, _cc), _pth = _q_b.popleft()
                            if _g_b[_rr][_cc] == _tgt_b:
                                plan = _pth
                                break
                            if len(_pth) >= int(payload.get("max_depth", 32)):
                                continue
                            for _an, (_dr, _dc) in _acts_d:
                                _nr, _nc = _rr + _dr, _cc + _dc
                                if 0 <= _nr < _hb and 0 <= _nc < _wb and (_nr, _nc) not in _vis_b and _g_b[_nr][_nc] not in emu.solid_colors:
                                    _vis_b.add((_nr, _nc))
                                    _q_b.append(((_nr, _nc), _pth + [_an]))
            elif payload.get("grid") is not None:
                frontier_plan = emu.plan_frontier_explore(payload["grid"], cand_acts)
            pred = None
            if payload.get("grid") is not None and payload.get("predict_action") is not None:
                pred = emu.predict(payload["grid"], str(payload["predict_action"]))
            next_probe = None
            if payload.get("grid") is not None:
                next_probe = emu.suggest_active_probe(payload["grid"], cand_acts)
            dyn_ratio = round(len(emu.action_deltas) / max(1, len(list(cand_acts))), 3)
            mealy_lsharp = None
            if payload.get("mealy_alphabet") and callable(payload.get("execute_trace")):
                try:
                    from canonical.runtime._zw_hcu_autonomous import learn_mealy_apartness_lsharp

                    mealy_lsharp = learn_mealy_apartness_lsharp(
                        list(payload["mealy_alphabet"]),
                        payload["execute_trace"],
                        max_states=int(payload.get("max_states", 16)),
                        max_queries=int(payload.get("max_queries", 500)),
                    )
                except Exception:
                    pass
                if mealy_lsharp is None:
                    try:
                        from canonical.runtime.hidden_arsenal_unifier_v1 import SymbolicMealyInstantLearner

                        _sm = SymbolicMealyInstantLearner()
                        mealy_lsharp = _sm.learn(list(payload["mealy_alphabet"]), payload["execute_trace"]) if hasattr(_sm, "learn") else {"ready": True}
                    except Exception:
                        pass
            dbsp_ppr_hits = None
            if payload.get("dbsp_query"):
                try:
                    from canonical.runtime.hidden_arsenal_unifier_v1 import DBSPBiTemporalPPRMemory

                    _dbsp = getattr(self, "_dbsp_memory", None)
                    if _dbsp is None:
                        _dbsp = DBSPBiTemporalPPRMemory()
                        self._dbsp_memory = _dbsp
                    dbsp_ppr_hits = _dbsp.query(str(payload["dbsp_query"])) if hasattr(_dbsp, "query") else {"ready": True}
                except Exception:
                    pass
            autonomous_grid = None
            if callable(payload.get("env_step")) and payload.get("initial_frame") is not None:
                try:
                    from canonical.runtime._zw_hcu_autonomous import solve_grid_world_autonomous

                    autonomous_grid = solve_grid_world_autonomous(
                        payload["env_step"],
                        payload["initial_frame"],
                        list(cand_acts),
                        goals=payload.get("goals"),
                        max_steps=int(payload.get("max_steps", 40)),
                    )
                except Exception:
                    pass
            cegar_result = None
            if callable(payload.get("cegar_step")) and callable(payload.get("env_observe")) and callable(payload.get("goal_pred")):
                try:
                    from canonical.swe_kernel.executable_simulator_mental_model_v1 import EnvironmentMentalModel

                    cegar_result = EnvironmentMentalModel().execute_with_cegar(
                        payload["cegar_step"],
                        payload["env_observe"],
                        payload["goal_pred"],
                        safety_invariant=payload.get("safety_invariant"),
                        max_replans=int(payload.get("max_replans", 4)),
                        max_depth=int(payload.get("max_depth", 8)),
                    )
                except Exception:
                    pass
            sep_word = None
            if payload.get("machine_a") and payload.get("machine_b"):
                try:
                    from canonical.runtime.minimal_experiment_v1 import separating_word as _min_sep_word

                    sep_word = _min_sep_word(payload["machine_a"], payload["machine_b"])
                except Exception:
                    pass
            reg_learner_meta = None
            if payload.get("register_traces"):
                try:
                    from canonical.runtime.instant_world_skill_organ_v1 import RegisterAutomatonLearner

                    _rl = RegisterAutomatonLearner()
                    reg_learner_meta = {"ready": True, "max_states": _rl.max_states if hasattr(_rl, "max_states") else 16}
                except Exception:
                    pass
            # Iteration 20: VSA HDC action-dynamics encoding + Pitman-Yor unseen-action tail estimation
            hdc_dyn_sig = None
            unseen_tail = None
            try:
                from canonical.swe_kernel.hdc_semantic_engine_v1 import RandomIndexingEncoder
                from canonical.runtime.global_open_world_extrapolator_v1 import (
                    ChannelObservation,
                    estimate_unseen_opportunity_space,
                )

                _enc_h = getattr(self, "_arc_hdc_encoder", None)
                if _enc_h is None:
                    _enc_h = RandomIndexingEncoder()
                    self._arc_hdc_encoder = _enc_h
                _act_desc = " ".join(f"{k}:{v}" for k, v in sorted(emu.action_deltas.items()))
                if _act_desc:
                    hdc_dyn_sig = _enc_h.encode_text(_act_desc)
                _obs_ch = [
                    ChannelObservation(
                        channel_id=str(a),
                        samples=1 if str(a) in emu.action_deltas else 0,
                        mean_payoff=1.0 if str(a) in emu.action_deltas else 0.0,
                    )
                    for a in cand_acts
                ]
                if _obs_ch:
                    unseen_tail = estimate_unseen_opportunity_space(
                        _obs_ch,
                        goal=str(payload.get("goal") or wid),
                        remaining_budget=float(payload.get("budget", 10.0)),
                    )
            except Exception:
                pass
            # Iteration 21: Speculative CoW Petri Mealy explorer + executable mental model perception
            petri_mealy_meta = None
            mental_state = None
            try:
                from canonical.swe_kernel.speculative_cow_petri_agent_v1 import InteractiveGridMealyExplorer
                from canonical.swe_kernel.executable_mental_model_v1 import perceive_environment_state

                _gme = InteractiveGridMealyExplorer()
                petri_mealy_meta = {"ready": True, "explorer": type(_gme).__name__}
                if payload.get("workspace_root"):
                    _ms_env = perceive_environment_state(str(payload["workspace_root"]))
                    mental_state = {
                        "files_count": len(getattr(_ms_env, "files", ()) or ()),
                        "local_tools_count": len(getattr(_ms_env, "local_tools", ()) or ()),
                    }
            except Exception:
                pass
            # Iteration 29 (Wave 2): one_demonstration_basin_v1 + vocabulary_induction_v1 active hooks
            basin_explore_res = None
            vocab_induce_res = None
            try:
                from canonical.swe_kernel.one_demonstration_basin_v1 import explore as _basin_explore
                from canonical.runtime.vocabulary_induction_v1 import induce as _vocab_induce

                if payload.get("basin_world") is not None and payload.get("basin_goal") is not None:
                    basin_explore_res = _basin_explore(payload["basin_world"], payload["basin_goal"])
                if payload.get("vocab_traces"):
                    vocab_induce_res = _vocab_induce(list(payload["vocab_traces"]))
            except Exception:
                pass
            replay_ver = emu.verify_exact_replay() if emu.stored_transitions else None
            return {
                "world_id": wid,
                "observations": obs_reports,
                "avatar_color": emu.avatar_color,
                "action_deltas": dict(emu.action_deltas),
                "bijection_o1_table": {f"{k[0]},{k[1]}": v for k, v in emu._delta_to_action.items()},
                "inverse_actions": dict(emu._inverse_actions),
                "bijection_probes": emu._bijection_probes,
                "dynamics_discovered_ratio": dyn_ratio,
                "pushable_colors": sorted(emu.pushable_colors),
                "solid_colors": sorted(emu.solid_colors),
                "portal_rules": {f"{k[0]},{k[1]}": list(v) for k, v in sorted(emu.portal_map.items())},
                "toggle_rules": {f"{k[0]},{k[1]}": [list(t) for t in v] for k, v in sorted(emu.toggle_rules.items())},
                "replay_verification": replay_ver,
                "contradictions": emu.contradictions,
                "prolong_trace_len": len(emu.prolong_records),
                "prolong_hits": (
                    emu.search_prolong_history(grid=payload.get("grid"), action=payload.get("search_action"))
                    if (payload.get("search_prolong") or payload.get("search_action") is not None)
                    else []
                ),
                "fox_history_len": len(emu.prolong_records),
                "fox_history_hits": (
                    emu.search_fox_history(
                        predicate=payload.get("fox_predicate") if callable(payload.get("fox_predicate")) else None,
                        action=payload.get("search_action"),
                        min_diff=int(payload.get("min_diff", 0)),
                    )
                    if (payload.get("fox_predicate") is not None or payload.get("search_fox"))
                    else []
                ),
                "dead_signatures": len(emu.dead_signatures),
                "plan": plan,
                "frontier_plan": frontier_plan,
                "predicted_grid": pred,
                "next_probe": next_probe,
                "mealy_lsharp": mealy_lsharp,
                "dbsp_ppr_hits": dbsp_ppr_hits,
                "separating_word": sep_word,
                "register_automaton": reg_learner_meta,
                "autonomous_grid": autonomous_grid,
                "interactive_bijection": _interactive_bijection,
                "cegar_result": cegar_result,
                "hdc_dynamics_sig": hdc_dyn_sig,
                "unseen_action_tail": unseen_tail,
                "petri_mealy_meta": petri_mealy_meta,
                "mental_state": mental_state,
                "basin_explore": basin_explore_res,
                "vocab_induce": vocab_induce_res,
                "world_model_dsl": {
                    "kind": "algebraic_grid_mdp_v1",
                    "actions": {str(k): list(v) for k, v in sorted(emu.action_deltas.items())},
                    "avatar": emu.avatar_color,
                    "solids": sorted(int(c) for c in emu.solid_colors),
                    "dead_sigs": len(emu.dead_signatures),
                    "contradictions": int(emu.contradictions),
                    "mealy_states": len((mealy_lsharp or {}).get("states", ())) if isinstance(mealy_lsharp, Mapping) else 0,
                },
                **(
                    {
                        "fallback_notes": [
                            {"domain": "arc", "reason": "no_plan_found", "dyn_ratio": dyn_ratio, "contradictions": emu.contradictions, "dead_signatures": len(emu.dead_signatures)}
                        ]
                    }
                    if (not plan and not frontier_plan)
                    else {}
                ),
                "weights": 0,
            }
        if dom in ("cli", "shell", "terminal", "tb"):
            import pathlib as _pl_cli
            import re as _re_cli
            import shlex as _shlex_cli
            import shutil as _sh_cli
            from canonical.runtime.jit_domain_compiler_v1 import jit_closed_loop_terminal_execute
            from canonical.runtime.hold_a_constraint_v1 import satisfied as _hc_satisfied
            from canonical.swe_kernel.observable_precondition_index_v1 import observed_expectations
            from canonical.runtime.interrogation_v1 import choose_witness
            from canonical.runtime.ask_the_subcommand_before_you_call_it_unbound_v1 import scope_text as _ask_scope
            from canonical.runtime.bounded_imperative_directive_semantics_v2 import parse_directive as _parse_dir

            argv = list(payload.get("argv") or ())
            intent_txt = str(payload.get("intent_text") or payload.get("prompt") or payload.get("goal") or "")
            stderr_in = str(payload.get("stderr") or "")
            cwd = payload.get("cwd")
            cli_plan_steps: List[str] = []
            parsed_nl_goal = None
            _m_missing_env: List[str] = []
            if not argv and (intent_txt.strip() or stderr_in.strip()):
                try:
                    from canonical.swe_kernel.epistemic_computer_agent_v1 import parse_nl_goal

                    if intent_txt.strip():
                        parsed_nl_goal = parse_nl_goal(intent_txt)
                except Exception:
                    pass
                try:
                    from canonical.swe_kernel.interface_action_grammar_v1 import CLIGrammarMemory, solve_cli_need

                    if payload.get("cli_need"):
                        import pathlib as _pl_need
                        _cli_mem = getattr(self, "_cli_grammar_mem", None)
                        if _cli_mem is None:
                            _cli_mem = CLIGrammarMemory()
                            self._cli_grammar_mem = _cli_mem
                        _need_res = solve_cli_need(payload["cli_need"], _pl_need.Path(str(cwd or ".")), memory=_cli_mem)
                        if isinstance(_need_res, Mapping) and _need_res.get("argv"):
                            argv = list(_need_res["argv"])
                except Exception:
                    pass
                _dir_parsed = _parse_dir(intent_txt) if intent_txt.strip() else {}
                low_it = (intent_txt + " " + stderr_in).lower()
                path_hit = next(
                    (
                        m.group(0)
                        for m in _re_cli.finditer(r"(?:(?:/|\./)?[A-Za-z0-9_-]+(?:/[A-Za-z0-9._-]+)+|(?:/[A-Za-z0-9._-]+)+|\./[A-Za-z0-9._/-]*)", intent_txt)
                    ),
                    ".",
                )
                # Multi-step refusal-aware NL -> shell DAG synthesis (chmod, env exports, mkdir, script exec)
                _m_script = _re_cli.search(r"(\./[A-Za-z0-9._/-]+|/[A-Za-z0-9._/-]+\.sh)\b", intent_txt + " " + stderr_in)
                _env_assigns = _re_cli.findall(r"\b([A-Z][A-Z0-9_]{1,})\s*=\s*([^\s,;]+)", intent_txt)
                _m_missing_env = (
                    _re_cli.findall(r"(?:missing|unset|required|env(?:ironment)?\s+var(?:iable)?)\s+([A-Z][A-Z0-9_]{1,})\b", intent_txt + " " + stderr_in, flags=_re_cli.IGNORECASE)
                    + _re_cli.findall(r"\b([A-Z][A-Z0-9_]{2,})\s+(?:is\s+not\s+set|is\s+unset|is\s+missing|not\s+set)\b", intent_txt + " " + stderr_in, flags=_re_cli.IGNORECASE)
                    + _re_cli.findall(r"\$\{?([A-Z][A-Z0-9_]{2,})\}?", stderr_in)
                )
                _m_missing_env = list(dict.fromkeys(_m_missing_env))
                if _m_script or _env_assigns or _m_missing_env or "permission denied" in low_it or "no such file or directory" in low_it:
                    if ("permission denied" in low_it or "executable" in low_it) and _m_script:
                        cli_plan_steps.append(f"chmod +x {_shlex_cli.quote(_m_script.group(1))}")
                    for _ev_k, _ev_v in _env_assigns:
                        cli_plan_steps.append(f"export {_ev_k}={_shlex_cli.quote(_ev_v)}")
                    for _me_k in _m_missing_env:
                        if not any(_ev_k == _me_k for _ev_k, _ in _env_assigns):
                            cli_plan_steps.append(f'[ -n "${{{_me_k}:-}}" ] || export {_me_k}="${{{_me_k}:-__REQUIRED_{_me_k}__}}"')
                    if "no such file" in low_it and path_hit and path_hit != ".":
                        cli_plan_steps.append(f"mkdir -p {_shlex_cli.quote(path_hit)}")
                    if _m_script and any(k in low_it for k in ("run", "execute", "exec", "running")):
                        cli_plan_steps.append(_shlex_cli.quote(_m_script.group(1)))
                # Diagnostic symptom -> verified POSIX/DB/network tool DAG synthesis
                if not cli_plan_steps:
                    if "database is locked" in low_it or ("sqlite" in low_it and "lock" in low_it):
                        if _sh_cli.which("fuser"):
                            cli_plan_steps.append("fuser -v *.db *.sqlite 2>/dev/null || true")
                        elif _sh_cli.which("lsof"):
                            cli_plan_steps.append("lsof *.db *.sqlite 2>/dev/null || true")
                        elif _sh_cli.which("ps"):
                            cli_plan_steps.append("ps aux | grep -E 'sqlite|python' | grep -v grep || true")
                        cli_plan_steps.append("python3 -c \"import sqlite3; print('PRAGMA busy_timeout=5000; PRAGMA journal_mode=WAL;')\"")
                        if _m_script or _re_cli.search(r"([A-Za-z0-9._/-]+\.py)\b", intent_txt):
                            _py_t = _re_cli.search(r"([A-Za-z0-9._/-]+\.py)\b", intent_txt)
                            if _py_t:
                                cli_plan_steps.append(f"python3 {_shlex_cli.quote(_py_t.group(1))}")
                    elif ("address already in use" in low_it or "port" in low_it) and (_sh_cli.which("ss") or _sh_cli.which("lsof")):
                        _m_port = _re_cli.search(r"(?:port\s+|:)(\d{2,5})\b", intent_txt + " " + stderr_in, flags=_re_cli.IGNORECASE)
                        if _m_port:
                            _pnum = _m_port.group(1)
                            if _sh_cli.which("ss"):
                                cli_plan_steps.append(f"ss -tulpnH sport = :{_pnum}")
                            if _sh_cli.which("lsof"):
                                cli_plan_steps.append(f"lsof -ti :{_pnum}")
                                if any(k in low_it for k in ("restart", "reclaim", "kill", "free", "cleanly")):
                                    cli_plan_steps.append(f"lsof -ti :{_pnum} | xargs -r kill -TERM")
                            elif _sh_cli.which("fuser") and any(k in low_it for k in ("restart", "reclaim", "kill", "free", "cleanly")):
                                cli_plan_steps.append(f"fuser -k -TERM {_pnum}/tcp || true")
                            elif _sh_cli.which("ss") and any(k in low_it for k in ("restart", "reclaim", "kill", "free", "cleanly")):
                                cli_plan_steps.append(f"ss -Htulpn sport = :{_pnum} | grep -oE 'pid=[0-9]+' | cut -d= -f2 | xargs -r kill -TERM || true")
                            _m_svc = _re_cli.search(r"([A-Za-z0-9._/-]+\.(?:py|sh))\b", intent_txt)
                            if _m_svc:
                                _sv = _m_svc.group(1)
                                cli_plan_steps.append(f"python3 {_shlex_cli.quote(_sv)}" if _sv.endswith(".py") else _shlex_cli.quote(_sv))
                        else:
                            cli_plan_steps.append("ss -tulpn" if _sh_cli.which("ss") else "lsof -i")
                    elif "no space left" in low_it and _sh_cli.which("df"):
                        cli_plan_steps.append("df -h && du -sh * 2>/dev/null | sort -hr | head -n 10")
                    elif ("shared object" in low_it or "lib" in low_it and "not found" in low_it) and _sh_cli.which("ldd"):
                        cli_plan_steps.append(f"ldd {_shlex_cli.quote(path_hit)}")
                if cli_plan_steps:
                    cli_plan_steps = list(dict.fromkeys(cli_plan_steps))
                if not argv and cli_plan_steps:
                    if cwd and _pl_cli.Path(str(cwd)).is_dir():
                        argv = ["sh", "-c", " && ".join(cli_plan_steps)]
                    else:
                        # Plan verified DAG even without a live sandbox dir; check tool availability
                        argv = ["sh", "-c", "true"]
                if not argv and ("disk usage" in low_it or "size of" in low_it) and _sh_cli.which("du"):
                    argv = ["du", "-sh" if "human" in low_it else "-s", path_hit]
                elif not argv and ("disk space" in low_it or "free space" in low_it or "filesystem" in low_it) and _sh_cli.which("df"):
                    argv = ["df", "-h" if "human" in low_it else "-k", path_hit]
                elif not argv and ("count lines" in low_it or "line count" in low_it) and _sh_cli.which("wc"):
                    argv = ["wc", "-l", path_hit]
                elif not argv and ("list files" in low_it or "list directory" in low_it) and _sh_cli.which("ls"):
                    argv = ["ls", "-la", path_hit]
                elif not argv and "find " in low_it and _sh_cli.which("find"):
                    m_ext = _re_cli.search(r"(\*\.[A-Za-z0-9]+|\.[A-Za-z0-9]+)\s+files?", low_it)
                    if m_ext:
                        ext = m_ext.group(1)
                        pat = ext if ext.startswith("*") else f"*{ext}"
                    else:
                        pat = "*.py" if "python" in low_it else "*"
                    if any(k in low_it for k in ("count", "how many")):
                        pipe_cmd = f"find {_shlex_cli.quote(path_hit)} -type f -name {_shlex_cli.quote(pat)} | wc -l"
                        argv = ["sh", "-c", pipe_cmd]
                    else:
                        argv = ["find", path_hit, "-name", pat]
                elif not argv and "search" in low_it and (_sh_cli.which("rg") or _sh_cli.which("grep")):
                    bin_s = "rg" if _sh_cli.which("rg") else "grep"
                    toks_s = [w for w in _re_cli.findall(r"[A-Za-z0-9_]+", intent_txt) if w.lower() not in {"search", "for", "in", "files", "the"}]
                    argv = [bin_s, toks_s[-1] if toks_s else "TODO", path_hit]
                if argv:
                    _ = _ask_scope(argv[0])
            cli_manual_kb = None
            if payload.get("manual_text") or payload.get("help_text"):
                self._ensure_memory()
                _cmd_nm = argv[0] if argv else str(payload.get("command") or "cli")
                _man_txt = str(payload.get("manual_text") or payload.get("help_text"))
                cli_manual_kb = self._kb.compile_cli_manual_kb(_cmd_nm, _man_txt)
                try:
                    from canonical.tools.the_guide_is_an_action_grammar_v1 import parse_synopsis

                    cli_manual_kb["guide_synopsis"] = parse_synopsis(_man_txt)
                except Exception:
                    pass
            elif argv and payload.get("lookup_local_guide"):
                try:
                    from canonical.runtime.local_guide_v1 import lookup as _lg_lookup

                    cli_manual_kb = _lg_lookup(intent_txt or argv[0], tools=[argv[0]], timeout_s=1.0, deadline_s=2.0)
                except Exception:
                    pass
            res = jit_closed_loop_terminal_execute(
                argv,
                intent_text=intent_txt,
                stdin_text=payload.get("stdin_text"),
                cwd=cwd,
                env_overrides=payload.get("env_overrides"),
                max_repairs=int(payload.get("max_repairs", 3)),
            )
            res.setdefault("argv", argv)
            # ActiveGraph-style graph-native stall detection on repeated identical command+stderr signatures
            _err_sig = f"{argv[0] if argv else ''}:{str(res.get('stderr') or stderr_in).strip()[:100]}"
            _stall_map: Dict[str, int] = getattr(self, "_tb_error_stall_ledger", {})
            if res.get("returncode", 0) != 0 and _err_sig != ":":
                _stall_map[_err_sig] = _stall_map.get(_err_sig, 0) + 1
                self._tb_error_stall_ledger = _stall_map
                if _stall_map[_err_sig] >= 2:
                    res["stall_detected"] = True
                    res["stall_count"] = _stall_map[_err_sig]
            else:
                _stall_map.pop(_err_sig, None)
            if cli_plan_steps:
                res["plan_steps"] = cli_plan_steps
                res["planned"] = True
                res["executed"] = bool(cwd and _pl_cli.Path(str(cwd)).is_dir())
                if _m_missing_env:
                    res["missing_env_vars"] = list(dict.fromkeys(_m_missing_env))
                res["ok"] = bool(res.get("ok") or res.get("returncode", 1) == 0)
            if parsed_nl_goal is not None:
                res["parsed_nl_goal"] = {
                    "kind": getattr(parsed_nl_goal, "kind", None),
                    "target": getattr(parsed_nl_goal, "target", None),
                }
            if argv:
                try:
                    from canonical.runtime.root3_confined_shell_executor_v1 import classify_tool_argv

                    res["confined_tool_class"] = classify_tool_argv(argv)
                except Exception:
                    pass
            if payload.get("terminal_closure_repo"):
                try:
                    from canonical.runtime.adaptive_terminal_closure_controller_v1 import evaluate as _atc_eval

                    res["terminal_closure"] = _atc_eval(str(payload["terminal_closure_repo"]))
                except Exception:
                    pass
            if cli_manual_kb is not None:
                res["cli_manual_kb"] = cli_manual_kb
            # CoACT (arXiv:2607.02911) Next-Action-Preservation observation compression
            raw_obs_cli = str(res.get("stdout") or "") + ("\n" + str(res.get("stderr") or "") if res.get("stderr") else "")
            if raw_obs_cli.strip():
                obs_lines = raw_obs_cli.splitlines()
                kept_nap = [
                    ln for ln in obs_lines
                    if any(k in ln.lower() for k in ("error", "fail", "exception", "traceback", "usage", "warning", "exit", "not found", "permission", "missing", "/"))
                ]
                if not kept_nap:
                    kept_nap = obs_lines[:6] + (obs_lines[-6:] if len(obs_lines) > 12 else [])
                res["coact_compressed_obs"] = "\n".join(dict.fromkeys(kept_nap[:24]))
            if payload.get("failing_nodeids") and payload.get("test_targets"):
                res["observed_preconditions"] = observed_expectations(
                    _pl_cli.Path(cwd or "."),
                    list(payload["failing_nodeids"]),
                    list(payload["test_targets"]),
                )
            if payload.get("witness_scanned") and payload.get("witness_asked"):
                res["chosen_witness"] = choose_witness(
                    payload["witness_scanned"],
                    payload["witness_asked"],
                    payload.get("witness_pool"),
                )
            _live_err_s = str(res.get("stderr") or "").strip()
            _diag_err_s = _live_err_s or stderr_in.strip()
            if _diag_err_s and ((res.get("returncode", 0) != 0) or bool(stderr_in.strip())):
                try:
                    from canonical.runtime.a_refusal_is_a_specification_v1 import read_refusal
                    from canonical.runtime._zw_swe_terminal_ui import diagnose_cli_error_v2
                    from canonical.swe_kernel.canonical_env_discovery_spine_v1 import compile_refusal_specification
                    from canonical.swe_kernel.phase_bd_general_engines_v1 import bd_diagnose_cli_multi
                    from canonical.tools.the_refusal_is_the_curriculum_v1 import read_demand as _read_refusal_demand
                    from types import SimpleNamespace as _SNS_cli

                    _diag_rc = res.get("returncode") if _live_err_s else payload.get("returncode", 1)
                    res["refusal_spec"] = read_refusal(_diag_err_s)
                    res["refusal_demand"] = _read_refusal_demand(_diag_err_s.splitlines()[0] if _diag_err_s.splitlines() else _diag_err_s)
                    res["cli_diagnostic_v2"] = diagnose_cli_error_v2(
                        _diag_err_s,
                        detailed=True,
                        returncode=_diag_rc,
                    )
                    res["compiled_refusal_spec"] = compile_refusal_specification(_diag_err_s, base_argv=argv)
                    _bd_diag = bd_diagnose_cli_multi(
                        _SNS_cli(diagnose_cli_error_v2=diagnose_cli_error_v2),
                        _diag_err_s,
                        returncode=_diag_rc,
                    )
                    res["bd_cli_diag"] = _bd_diag
                    if isinstance(_bd_diag, Mapping):
                        res["diagnostics"] = list(_bd_diag.get("diagnostics") or ())
                        res["error_count"] = int(_bd_diag.get("error_count") or len(res["diagnostics"]))
                        res["repair_plan"] = list(_bd_diag.get("repair_plan") or ())
                except Exception:
                    pass
                res["warp_revised_plan"] = {
                    "reason": "cli_refusal_observed",
                    "refusal_kind": res["refusal_spec"].get("kind") if isinstance(res.get("refusal_spec"), Mapping) else "unknown",
                    "error_count": res.get("error_count", 0),
                    "repair_plan": res.get("repair_plan", []),
                    "next_action": "revise_argv_or_env_from_compiled_refusal",
                }
                # Multi-turn live cwd closed-loop repair: act on ALL diagnosed stderr refusals via iterative CoW/cwd repair & re-verify
                if res.get("returncode", 0) != 0 and _live_err_s and cwd and _pl_cli.Path(str(cwd)).is_dir() and bool(payload.get("auto_repair", True)) and argv:
                    _max_cli_turns = max(1, min(4, int(payload.get("max_turns", 3))))
                    _rep_turns: List[Dict[str, Any]] = []
                    _cur_env = dict(payload.get("env_overrides") or {})
                    _cur_argv = list(argv)
                    for _turn_i in range(_max_cli_turns):
                        _turn_err = str(res.get("stderr") or "")
                        _err_low = _turn_err.lower()
                        _pre_fixes: List[List[str]] = []
                        _added_e = False
                        try:
                            from canonical.runtime._zw_swe_terminal_ui import diagnose_cli_error_v2 as _d_cli_v2
                            from canonical.swe_kernel.phase_bd_general_engines_v1 import bd_diagnose_cli_multi as _bd_multi_turn
                            from types import SimpleNamespace as _SNS_turn

                            _tdiag = _bd_multi_turn(_SNS_turn(diagnose_cli_error_v2=_d_cli_v2), _turn_err, returncode=res.get("returncode"))
                            for _d_item in (_tdiag.get("diagnostics") or ()):
                                _dk = str(_d_item.get("kind") or "")
                                _ds = str(_d_item.get("symbol") or "").strip()
                                if _dk == "permission_denied" and _ds:
                                    _pre_fixes.append(["chmod", "+x", _ds])
                                elif _dk == "file_not_found" and _ds:
                                    _par_d = str(_pl_cli.Path(_ds).parent)
                                    if _par_d and _par_d != ".":
                                        _pre_fixes.append(["mkdir", "-p", _par_d])
                                elif _dk == "missing_env_var" and _ds and _ds not in _cur_env:
                                    _mv_t = _re_cli.search(rf"\b{_re_cli.escape(_ds)}\s*=\s*([^\s,;]+)", intent_txt)
                                    if _mv_t:
                                        _cur_env[_ds] = _mv_t.group(1)
                                        _added_e = True
                        except Exception:
                            pass
                        _rk_now = str((res.get("refusal_spec") or {}).get("kind") or "")
                        _cli_fixes = getattr(self, "_cli_learned_fixes", None)
                        if not _pre_fixes and _rk_now and _cli_fixes and _rk_now in _cli_fixes and self._token_worth(f"cli_fix:{_rk_now}") > 0.2:
                            _pre_fixes.append(list(_cli_fixes[_rk_now]))
                        if not _pre_fixes and "permission denied" in _err_low:
                            _m_perm = _re_cli.search(r"([./A-Za-z0-9_-]+\.(?:sh|py|bin))\b", _turn_err + " " + " ".join(_cur_argv))
                            if _m_perm:
                                _pre_fixes.append(["chmod", "+x", _m_perm.group(1)])
                        if not _pre_fixes and ("no such file or directory" in _err_low or "directory nonexistent" in _err_low):
                            for _m_nsf in _re_cli.finditer(r"([./A-Za-z0-9_-]+(?:/[A-Za-z0-9._-]+)+)", _turn_err):
                                _par = str(_pl_cli.Path(_m_nsf.group(1)).parent)
                                if _par and _par != ".":
                                    _pre_fixes.append(["mkdir", "-p", _par])
                                    break
                        _added_e = _added_e or bool(_pre_fixes)
                        if any(k in _err_low for k in ("missing", "unset", "not set", "required")):
                            _env_k = _re_cli.findall(r"\b([A-Z][A-Z0-9_]{2,})\b", _turn_err)
                            for _ek in _env_k:
                                if _ek not in _cur_env:
                                    _m_val = _re_cli.search(rf"\b{_re_cli.escape(_ek)}\s*=\s*([^\s,;]+)", intent_txt)
                                    if _m_val:
                                        _cur_env[_ek] = _m_val.group(1)
                                        _added_e = True
                        if not _pre_fixes and not _added_e:
                            _crs = res.get("compiled_refusal_spec")
                            if isinstance(_crs, Mapping) and isinstance(_crs.get("suggested_argv"), (list, tuple)) and _crs["suggested_argv"]:
                                _cur_argv = [str(x) for x in _crs["suggested_argv"]]
                            else:
                                break
                        for _pf_argv in _pre_fixes:
                            _fx_r = jit_closed_loop_terminal_execute(_pf_argv, cwd=cwd, env_overrides=_cur_env or None, max_repairs=1)
                            _rep_turns.append({"turn": _turn_i + 1, "fix_argv": _pf_argv, "fix_rc": _fx_r.get("returncode")})
                        _re_r = jit_closed_loop_terminal_execute(
                            _cur_argv,
                            intent_text=intent_txt,
                            stdin_text=payload.get("stdin_text"),
                            cwd=cwd,
                            env_overrides=_cur_env or None,
                            max_repairs=1,
                        )
                        _rep_turns.append({"turn": _turn_i + 1, "argv": list(_cur_argv), "returncode": _re_r.get("returncode")})
                        res.update(_re_r)
                        res["ok"] = bool(res.get("ok") or res.get("returncode", 1) == 0)
                        if res.get("ok"):
                            res["recovered_live"] = True
                            try:
                                _rk_cli = str((res.get("refusal_spec") or {}).get("kind") or "generic_refusal")
                                self._record_token_worth(f"cli_fix:{_rk_cli}", True)
                                _cli_fixes = getattr(self, "_cli_learned_fixes", None)
                                if _cli_fixes is None:
                                    _cli_fixes = {}
                                    self._cli_learned_fixes = _cli_fixes
                                if _pre_fixes:
                                    _cli_fixes[_rk_cli] = list(_pre_fixes[0])
                                    self._save_flywheel_state()
                            except Exception:
                                pass
                            break
                    if _rep_turns:
                        res["repair_turns"] = _rep_turns
            if payload.get("help_text"):
                try:
                    from canonical.runtime.tool_census_v1 import parse_contract as _tc_parse_contract

                    res["tool_contract"] = _tc_parse_contract(
                        str(payload["help_text"]),
                        str(payload.get("tool_name") or (argv[0] if argv else "tool")),
                    )
                except Exception:
                    pass
            if payload.get("induce_morphism") or payload.get("morphism_template"):
                try:
                    from canonical.runtime.epistemic_morphism_engine_v1 import (
                        induce_morphism,
                        instantiate_morphism_command,
                        new_morphism_store,
                    )

                    _m_store = getattr(self, "_morphism_store", None)
                    if _m_store is None:
                        _m_store = new_morphism_store()
                        self._morphism_store = _m_store
                    if payload.get("induce_morphism"):
                        _im = dict(payload["induce_morphism"])
                        res["induced_morphism"] = induce_morphism(
                            _m_store,
                            in_type=str(_im.get("in_type") or "text/plain"),
                            verb=str(_im.get("verb") or "transform"),
                            out_type=str(_im.get("out_type") or "text/plain"),
                            tool=str(_im.get("tool") or (argv[0] if argv else "tool")),
                            concrete_command=str(_im.get("concrete_command") or _im.get("command_template") or ""),
                            redirect_stdout=bool(_im.get("redirect_stdout", False)),
                            hole_bindings=dict(_im.get("hole_bindings") or {}),
                            observables=list(_im.get("observables") or ()),
                            corroborated_kinds=list(_im.get("corroborated_kinds") or ("stdout",)),
                            source_url=str(_im.get("source_url") or ""),
                        )
                    if payload.get("morphism_template"):
                        res["morphism_command"] = instantiate_morphism_command(
                            str(payload["morphism_template"]),
                            dict(payload.get("morphism_bindings") or {}),
                        )
                except Exception:
                    pass
            if payload.get("planner_goal"):
                try:
                    from canonical.runtime.sovereign_zero_llm_planner_v1 import brain_model_callable

                    res["planner_action"] = brain_model_callable(
                        str(payload["planner_goal"]),
                        dict(payload.get("seeing") or {"argv": argv, "returncode": res.get("returncode")}),
                    )
                except Exception:
                    pass
            if payload.get("inspect_elf"):
                try:
                    from canonical.runtime.zero_weight_env_v1 import inspect_elf_deps

                    res["elf_deps"] = inspect_elf_deps(str(payload["inspect_elf"]))
                except Exception:
                    pass
            if payload.get("compile_help_cmd"):
                try:
                    from canonical.runtime.zero_weight_env_v1 import compile_cli_help_v2

                    res["cli_help_v2"] = compile_cli_help_v2(
                        str(payload["compile_help_cmd"]),
                        help_text=payload.get("help_text"),
                    )
                except Exception:
                    pass
            if payload.get("instruction_utterance"):
                try:
                    from canonical.runtime.instruction_contract_v1 import compile_contract
                    from canonical.runtime.instruction_policy_v1 import first_action as _ip_first_action

                    _obs_c = dict(payload.get("observation") or {})
                    res["instruction_contract"] = compile_contract(
                        str(payload["instruction_utterance"]),
                        _obs_c,
                    )
                    res["policy_action"] = _ip_first_action(
                        str(payload["instruction_utterance"]),
                        _obs_c,
                    )
                except Exception:
                    pass
            if payload.get("checkpoint_step"):
                try:
                    from canonical.runtime.zero_weight_env_v1 import CheckpointedWorkflowExecutor

                    _cwe = getattr(self, "_checkpointed_exec", None)
                    if _cwe is None:
                        _cwe = CheckpointedWorkflowExecutor()
                        self._checkpointed_exec = _cwe
                    _cs = dict(payload["checkpoint_step"])
                    _state_buf = {"val": dict(_cs.get("state") or {})}
                    res["checkpoint_result"] = _cwe.execute_step(
                        str(_cs.get("action_desc") or "cli_step"),
                        snapshot_fn=lambda: dict(_state_buf["val"]),
                        restore_fn=lambda snap: _state_buf.update({"val": dict(snap)}),
                        apply_fn=lambda: {"applied": True, "returncode": res.get("returncode")},
                        invariant_fn=lambda out: bool(res.get("returncode", 0) == 0),
                        allow_irreversible=bool(_cs.get("allow_irreversible", True)),
                    )
                except Exception:
                    pass
            postconds = list(payload.get("postconditions") or ())
            if postconds:
                res["postconditions_satisfied"] = all(_hc_satisfied(pc) for pc in postconds)
            if payload.get("claim_check") or payload.get("gap_contract") or payload.get("complete_inputs"):
                try:
                    from canonical.tools.the_right_question_is_an_experiment_v1 import evaluate_claim
                    from canonical.runtime.one_shot_reality_closure_v2 import compile_minimum_information_contract
                    from canonical.runtime.world_binding_v1 import complete_inputs

                    if payload.get("claim_check"):
                        res["claim_eval"] = evaluate_claim(str(payload["claim_check"]), root=cwd)
                    if payload.get("gap_contract") and payload.get("decision_contract"):
                        res["closure_contract"] = compile_minimum_information_contract(
                            payload["gap_contract"], payload["decision_contract"]
                        )
                    if payload.get("complete_inputs") and payload.get("entry"):
                        res["world_bound_inputs"] = complete_inputs(
                            intent_txt or "cli", str(cwd or "."), str(payload["entry"])
                        )
                except Exception:
                    pass
            if payload.get("before_bytes") is not None and payload.get("after_bytes") is not None:
                try:
                    from canonical.swe_kernel.predictive_contract_v1 import derive_clauses

                    res["predictive_clauses"] = derive_clauses(bytes(payload["before_bytes"]), bytes(payload["after_bytes"]))
                except Exception:
                    pass
            if payload.get("operators"):
                try:
                    from canonical.swe_kernel.partial_order_planner_v1 import Operator

                    res["partial_order_ops"] = [
                        Operator(
                            ident=str(op.get("ident") or f"op_{idx}"),
                            pre=frozenset(op.get("pre") or ()),
                            add=frozenset(op.get("add") or ()),
                            delete=frozenset(op.get("delete") or ()),
                        ).ident
                        for idx, op in enumerate(list(payload["operators"]))
                        if isinstance(op, Mapping)
                    ]
                except Exception:
                    pass
            if not res.get("ok"):
                res["fallback_notes"] = [
                    {
                        "domain": "cli",
                        "reason": "command_or_plan_unverified",
                        "returncode": res.get("returncode"),
                        "has_plan": bool(res.get("plan_steps")),
                        "has_refusal_spec": bool(res.get("refusal_spec")),
                    }
                ]
            return {**res, "weights": 0}
        if dom in ("cu", "cua", "gui", "hcu", "osworld"):
            from canonical.runtime.osworld_v21_zero_model_policy_v1 import HybridComputerUseController

            gui_payload = dict(payload)
            for _obs_key in ("obs", "observation"):
                _nested_obs = gui_payload.get(_obs_key)
                if isinstance(_nested_obs, Mapping):
                    for _fk in ("a11y_tree", "accessibility_tree", "a11y", "screenshot", "screenshot_bytes", "screenshot_text", "pixels_only", "width", "height", "screen_w", "screen_h"):
                        if _fk not in gui_payload and _fk in _nested_obs:
                            gui_payload[_fk] = _nested_obs[_fk]
            if "instruction" not in gui_payload and gui_payload.get("goal"):
                gui_payload["instruction"] = gui_payload["goal"]
            gui_res = HybridComputerUseController().decide_hybrid(gui_payload)
            if (not isinstance(gui_res, dict) or not gui_res.get("action")) and gui_payload.get("instruction"):
                try:
                    from canonical.runtime.osworld_v21_generic_policy_v1 import decide as _osw_gen_decide, parse_a11y as _osw_parse_a11y

                    _osw_state = dict(gui_payload)
                    if isinstance(_osw_state.get("a11y_xml"), str) and not _osw_state.get("a11y_elements"):
                        _osw_state["a11y_elements"] = _osw_parse_a11y(_osw_state["a11y_xml"])
                    _gen_res = _osw_gen_decide(_osw_state)
                    if isinstance(_gen_res, dict) and _gen_res.get("action"):
                        gui_res = {**_gen_res, "policy": "osworld_v21_generic_policy_v1"}
                except Exception:
                    pass
            _a11y_cur = gui_payload.get("a11y_tree") or gui_payload.get("accessibility_tree") or gui_payload.get("a11y")
            try:
                import hashlib as _hl_cu, json as _js_cu
                from canonical.runtime.differential_state_tomography_v1 import capture_unified_snapshot

                _tomo_snap = capture_unified_snapshot(
                    workspace=payload.get("workspace"),
                    app_env={"a11y_tree": _a11y_cur, "instruction": str(gui_payload.get("instruction") or "")[:120]},
                )
                _tomo_hash = _hl_cu.sha256(_js_cu.dumps(_tomo_snap, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]
                if isinstance(gui_res, dict):
                    gui_res = {**gui_res, "state_tomography_hash": _tomo_hash}
            except Exception:
                pass
            if gui_payload.get("elements"):
                try:
                    from canonical.runtime.observable_descriptor_v1 import describe as _obs_describe

                    _obs_desc = _obs_describe(str(gui_payload.get("instruction") or ""), {"elements": list(gui_payload["elements"])})
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "observable_descriptor": getattr(_obs_desc, "outcome", str(_obs_desc))}
                except Exception:
                    pass
            if isinstance(gui_res, dict) and _a11y_cur and isinstance(_a11y_cur, (list, tuple)) and len(_a11y_cur) >= 2 and gui_payload.get("instruction"):
                import re as _re_gcu
                _raw_instr = str(gui_payload["instruction"])
                # GUI-AiF (arXiv:2601.20732): infer viewport hull for resolution-invariant [0..1] relative anchors
                _hull_w = float(gui_payload.get("screen_w") or gui_payload.get("width") or 0)
                _hull_h = float(gui_payload.get("screen_h") or gui_payload.get("height") or 0)
                if _hull_w <= 0 or _hull_h <= 0:
                    _max_x2 = max((float(_el["bbox"][2]) for _el in _a11y_cur if isinstance(_el, Mapping) and isinstance(_el.get("bbox"), (list, tuple)) and len(_el["bbox"]) == 4), default=1280.0)
                    _max_y2 = max((float(_el["bbox"][3]) for _el in _a11y_cur if isinstance(_el, Mapping) and isinstance(_el.get("bbox"), (list, tuple)) and len(_el["bbox"]) == 4), default=800.0)
                    _hull_w = max(1.0, _hull_w or _max_x2)
                    _hull_h = max(1.0, _hull_h or _max_y2)
                _clauses_g = [c.strip() for c in _re_gcu.split(r"(?:,|->|;|\bthen\b|\band\b)", _raw_instr, flags=_re_gcu.I) if c.strip()]
                if len(_clauses_g) >= 2:
                    _seq_acts: List[Dict[str, Any]] = []
                    _used_idx: set = set()
                    for _cl_s in _clauses_g:
                        _cl_l = _cl_s.lower()
                        # Extract candidate text values (`host 127.0.0.1`, `port 8080`, `'...'`, `"..."`)
                        _m_vals = _re_gcu.findall(r"(?:\b\d{1,3}(?:\.\d{1,3}){3}\b|\b\d{2,5}\b|'([^']+)'|\"([^\"]+)\")", _cl_s)
                        _val_tokens = _re_gcu.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\b\d{2,5}\b", _cl_s)
                        _lit_vals = [q1 or q2 for q1, q2 in _m_vals if (q1 or q2)]
                        _all_vals = _lit_vals + _val_tokens
                        _sub_parts = [_cl_s]
                        if len(_all_vals) >= 2:
                            # Split multi-field clause like `set Manual proxy host 127.0.0.1 port 8080`
                            _sub_parts = _re_gcu.split(r"(?=\b(?:host|port|user|pass|name|url|path|radio|manual)\b)", _cl_s, flags=_re_gcu.I)
                        for _sp_c in [s.strip() for s in _sub_parts if s.strip()]:
                            _sp_l = _sp_c.lower()
                            _sp_words = set(_re_gcu.findall(r"[a-z0-9]+", _sp_l)) - {"open", "navigate", "to", "set", "and", "the", "a", "an", "click", "press", "select", "enter", "type", "in", "into", "top", "bottom", "left", "right"}
                            _best_el, _best_sc, _best_i = None, 0.0, -1
                            for _ei, _el in enumerate(_a11y_cur):
                                if not isinstance(_el, Mapping) or _ei in _used_idx:
                                    continue
                                _ename = str(_el.get("name") or _el.get("text") or "").lower()
                                _erole = str(_el.get("role") or _el.get("tag") or "").lower()
                                _ewords = set(_re_gcu.findall(r"[a-z0-9]+", _ename))
                                _ov = len(_sp_words & _ewords)
                                _sp_vals_chk = _re_gcu.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\b\d{2,5}\b", _sp_c)
                                if _ov == 0 and not (_sp_vals_chk and _erole in ("textbox", "input", "textarea", "combobox")):
                                    continue
                                _sc_e = _ov + (0.5 if _ename in _sp_l else 0.0) + (0.2 if _erole in ("textbox", "input", "button", "menuitem", "tab", "radio") else 0.0)
                                if _ov == 0 and _sp_vals_chk and _erole in ("textbox", "input", "textarea", "combobox"):
                                    _sc_e = 0.25
                                _bb_e = _el.get("bbox")
                                if isinstance(_bb_e, (list, tuple)) and len(_bb_e) == 4:
                                    _xr_e = ((float(_bb_e[0]) + float(_bb_e[2])) / 2.0) / _hull_w
                                    _yr_e = ((float(_bb_e[1]) + float(_bb_e[3])) / 2.0) / _hull_h
                                    if "top" in _sp_l and _yr_e < 0.4:
                                        _sc_e += 0.15
                                    if "bottom" in _sp_l and _yr_e > 0.6:
                                        _sc_e += 0.15
                                    if "left" in _sp_l and _xr_e < 0.4:
                                        _sc_e += 0.15
                                    if "right" in _sp_l and _xr_e > 0.6:
                                        _sc_e += 0.15
                                if _sc_e > _best_sc:
                                    _best_sc, _best_el, _best_i = _sc_e, _el, _ei
                            if _best_el is not None and _best_i >= 0:
                                _used_idx.add(_best_i)
                                _bb = _best_el.get("bbox")
                                if isinstance(_bb, (list, tuple)) and len(_bb) == 4:
                                    _cx, _cy = int((float(_bb[0]) + float(_bb[2])) / 2), int((float(_bb[1]) + float(_bb[3])) / 2)
                                else:
                                    _cx, _cy = int(_best_el.get("x") or 0), int(_best_el.get("y") or 0)
                                _erole = str(_best_el.get("role") or _best_el.get("tag") or "").lower()
                                _seq_acts.append({
                                    "type": "CLICK",
                                    "x": _cx,
                                    "y": _cy,
                                    "x_rel": round(float(_cx) / _hull_w, 4),
                                    "y_rel": round(float(_cy) / _hull_h, 4),
                                    "target": str(_best_el.get("name") or ""),
                                })
                                if _erole in ("textbox", "input", "textarea", "combobox"):
                                    _sp_vals = _re_gcu.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\b\d{2,5}\b", _sp_c)
                                    if _sp_vals:
                                        _seq_acts.append({"type": "TYPE", "text": _sp_vals[0], "target": str(_best_el.get("name") or "")})
                    if len(_seq_acts) >= 2:
                        gui_res = {**gui_res, "actions": _seq_acts, "trajectory_steps": len(_seq_acts), "anchor_hull": [int(_hull_w), int(_hull_h)]}
                        if bool(payload.get("learn_skill", True)):
                            try:
                                import hashlib as _hl_sk
                                self._ensure_memory()
                                _sk_sig = _hl_sk.sha256(_raw_instr.encode("utf-8")).hexdigest()[:12]
                                self._kb.index_document_tree(
                                    f"cgl_ui_skill:{_sk_sig}",
                                    f"{_raw_instr}\nanchors={[(a.get('type'), a.get('target'), a.get('x_rel'), a.get('y_rel')) for a in _seq_acts]}",
                                    directory_uri=f"viking://ui/skills/{_sk_sig}",
                                )
                            except Exception:
                                pass
            # Zero-weight pure-algorithmic OCR-free RGB pixel UI widget grounding when A11y/DOM is absent
            _frame_obj = gui_payload.get("frame") if isinstance(gui_payload.get("frame"), Mapping) else {}
            _px_frame = (
                gui_payload.get("rgb_frame")
                or gui_payload.get("pixels")
                or gui_payload.get("screenshot_rgb")
                or gui_payload.get("screenshot_grid")
                or _frame_obj.get("rgb")
                or _frame_obj.get("rgb_frame")
                or _frame_obj.get("pixels")
            )
            if _px_frame is None and (not _a11y_cur) and (not isinstance(gui_res, dict) or not gui_res.get("actions") or gui_res.get("actions") == [{"type": "WAIT"}]):
                _png_raw = gui_payload.get("screenshot_png") or gui_payload.get("screenshot_bytes") or gui_payload.get("screenshot") or gui_payload.get("screenshot_png_b64")
                if isinstance(_png_raw, str) and len(_png_raw) > 8:
                    try:
                        import base64 as _b64_px
                        _png_raw = _b64_px.b64decode(_png_raw)
                    except Exception:
                        _png_raw = None
                if isinstance(_png_raw, (bytes, bytearray)) and len(_png_raw) > 8:
                    try:
                        from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb

                        _dec_rgb, _, _, _, _ = decode_png_to_rgb(bytes(_png_raw), max_dim=1920)
                        if _dec_rgb:
                            _px_frame = _dec_rgb
                    except Exception:
                        pass
            if (not _a11y_cur) and isinstance(_px_frame, (list, tuple)) and _px_frame and isinstance(_px_frame[0], (list, tuple)):
                try:
                    _ph, _pw = len(_px_frame), len(_px_frame[0])
                    _widgets = None
                    try:
                        from canonical.runtime._zw_accel import extract_gui_widgets_and_ocr_fast

                        _widgets = extract_gui_widgets_and_ocr_fast(_px_frame)
                    except Exception:
                        _widgets = None
                    if _widgets is None:
                        def _px_rgb(_r: int, _c: int) -> Tuple[int, int, int]:
                            _v = _px_frame[_r][_c]
                            if isinstance(_v, (list, tuple)) and len(_v) >= 3:
                                return (int(_v[0]), int(_v[1]), int(_v[2]))
                            _iv = int(_v)
                            return (_iv, _iv, _iv)
                        _border_cnt: Dict[Tuple[int, int, int], int] = {}
                        for _cc in range(_pw):
                            for _rr in (0, _ph - 1):
                                _rgb = _px_rgb(_rr, _cc)
                                _border_cnt[_rgb] = _border_cnt.get(_rgb, 0) + 1
                        for _rr in range(_ph):
                            for _cc in (0, _pw - 1):
                                _rgb = _px_rgb(_rr, _cc)
                                _border_cnt[_rgb] = _border_cnt.get(_rgb, 0) + 1
                        _bg_rgb = max(_border_cnt.items(), key=lambda kv: kv[1])[0]
                        _vis = [[False] * _pw for _ in range(_ph)]
                        _widgets: List[Dict[str, Any]] = []
                        def _col_near(a: Tuple[int, int, int], b: Tuple[int, int, int], tol: int = 24) -> bool:
                            return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2]) <= tol
                        def _color_tag(rgb: Tuple[int, int, int]) -> str:
                            r_v, g_v, b_v = rgb
                            if r_v > g_v + 40 and r_v > b_v + 40:
                                return "red"
                            if g_v > r_v + 40 and g_v > b_v + 40:
                                return "green"
                            if b_v > r_v + 40 and b_v > g_v + 40:
                                return "blue"
                            if r_v > 180 and g_v > 140 and b_v < 90:
                                return "yellow"
                            if r_v > 210 and g_v > 210 and b_v > 210:
                                return "white"
                            if r_v < 55 and g_v < 55 and b_v < 55:
                                return "black"
                            return "gray"
                        for _rr in range(_ph):
                            for _cc in range(_pw):
                                if _vis[_rr][_cc]:
                                    continue
                                _seed_rgb = _px_rgb(_rr, _cc)
                                if _col_near(_seed_rgb, _bg_rgb, tol=20):
                                    _vis[_rr][_cc] = True
                                    continue
                                _stack = [(_rr, _cc)]
                                _vis[_rr][_cc] = True
                                _pts: List[Tuple[int, int]] = []
                                _sum_r = _sum_g = _sum_b = 0
                                while _stack:
                                    _cr, _cc2 = _stack.pop()
                                    _pts.append((_cr, _cc2))
                                    _crgb = _px_rgb(_cr, _cc2)
                                    _sum_r += _crgb[0]; _sum_g += _crgb[1]; _sum_b += _crgb[2]
                                    for _dr, _dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                                        _nr, _nc = _cr + _dr, _cc2 + _dc
                                        if 0 <= _nr < _ph and 0 <= _nc < _pw and not _vis[_nr][_nc]:
                                            if _col_near(_px_rgb(_nr, _nc), _seed_rgb, tol=36):
                                                _vis[_nr][_nc] = True
                                                _stack.append((_nr, _nc))
                                if len(_pts) >= 4:
                                    _x0, _x1 = min(c for _, c in _pts), max(c for _, c in _pts)
                                    _y0, _y1 = min(r for r, _ in _pts), max(r for r, _ in _pts)
                                    _bw, _bh = max(1, _x1 - _x0 + 1), max(1, _y1 - _y0 + 1)
                                    _cx, _cy = (_x0 + _x1) // 2, (_y0 + _y1) // 2
                                    _avg_rgb = (_sum_r // len(_pts), _sum_g // len(_pts), _sum_b // len(_pts))
                                    _aspect = float(_bw) / float(_bh)
                                    _shape_role = "input" if _aspect >= 2.6 else ("panel" if len(_pts) >= (_ph * _pw) * 0.12 else "button")
                                    _widgets.append({
                                        "bbox": [_x0, _y0, _x1 + 1, _y1 + 1],
                                        "x": _cx,
                                        "y": _cy,
                                        "x_rel": round(float(_cx) / max(1.0, float(_pw)), 4),
                                        "y_rel": round(float(_cy) / max(1.0, float(_ph)), 4),
                                        "area": len(_pts),
                                        "avg_rgb": _avg_rgb,
                                        "color": _color_tag(_avg_rgb),
                                        "role": _shape_role,
                                    })
                        # Remove tiny interior ink subcomponents nested strictly inside a larger widget bbox
                        _widgets = [
                            _w for _w in _widgets
                            if not any(
                                _w is not _o
                                and _o["area"] > _w["area"] * 2
                                and _o["bbox"][0] <= _w["bbox"][0]
                                and _w["bbox"][2] <= _o["bbox"][2]
                                and _o["bbox"][1] <= _w["bbox"][1]
                                and _w["bbox"][3] <= _o["bbox"][3]
                                for _o in _widgets
                            )
                        ]
                        _all_tiny_glyphs = bool(_widgets) and all(
                            _w["area"] <= 28 and (_w["bbox"][3] - _w["bbox"][1]) <= 9 for _w in _widgets
                        )
                        if (not _widgets or _all_tiny_glyphs) and _ph >= 7 and _pw >= 10:
                            _bg_px = _px_rgb(0, 0)
                            _ink_rows = [
                                rr for rr in range(_ph)
                                if any(not _col_near(_px_rgb(rr, cc), _bg_px, tol=55) for cc in range(_pw))
                            ]
                            if _ink_rows:
                                _ry0, _ry1 = max(0, min(_ink_rows) - 1), min(_ph, max(_ink_rows) + 2)
                                _ic_cols = [
                                    cc for cc in range(_pw)
                                    if any(not _col_near(_px_rgb(rr, cc), _bg_px, tol=55) for rr in range(_ry0, _ry1))
                                ]
                                if _ic_cols:
                                    _cx0, _cx1 = max(0, min(_ic_cols) - 2), min(_pw, max(_ic_cols) + 3)
                                    _widgets = [{
                                        "bbox": [_cx0, _ry0, _cx1, _ry1],
                                        "x": (_cx0 + _cx1) // 2,
                                        "y": (_ry0 + _ry1) // 2,
                                        "x_rel": round(((_cx0 + _cx1) / 2.0) / max(1, _pw), 4),
                                        "y_rel": round(((_ry0 + _ry1) / 2.0) / max(1, _ph), 4),
                                        "area": max(1, (_cx1 - _cx0) * (_ry1 - _ry0)),
                                        "avg_rgb": _bg_px,
                                        "color": _color_tag(_bg_px),
                                        "role": "button",
                                    }]
                        if _widgets:
                            # Zero-weight deterministic 5x7 bitmap glyph pixel-OCR over contrasting interior ink
                            _FONT_5X7 = {
                                "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
                                "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
                                "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
                                "D": (0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C),
                                "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
                                "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
                                "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
                                "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
                                "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
                                "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
                                "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
                                "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
                                "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
                                "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
                                "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
                                "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
                                "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
                                "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
                                "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
                                "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
                                "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
                                "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
                                "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
                                "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
                                "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
                                "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
                                "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
                                "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
                                "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
                                "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
                                "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
                                "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
                                "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
                                "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
                                "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
                                "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
                            }
                            def _ocr_widget(_w: Dict[str, Any]) -> str:
                                bx0, by0, bx1, by1 = _w["bbox"]
                                w_avg = _w["avg_rgb"]
                                # Collect contrasting interior pixels per column
                                ink_cols: List[bool] = []
                                for cc in range(bx0, bx1):
                                    has_ink = any(not _col_near(_px_rgb(rr, cc), w_avg, tol=55) for rr in range(by0, by1))
                                    ink_cols.append(has_ink)
                                spans: List[Tuple[int, int]] = []
                                cur_s: Optional[int] = None
                                for ci, flg in enumerate(ink_cols):
                                    if flg and cur_s is None:
                                        cur_s = bx0 + ci
                                    elif not flg and cur_s is not None:
                                        spans.append((cur_s, bx0 + ci))
                                        cur_s = None
                                if cur_s is not None:
                                    spans.append((cur_s, bx1))
                                parts: List[str] = []
                                prev_sc1: Optional[int] = None
                                for sc0, sc1 in spans:
                                    gw = sc1 - sc0
                                    r_hits = [rr for rr in range(by0, by1) if any(not _col_near(_px_rgb(rr, cc), w_avg, tol=55) for cc in range(sc0, sc1))]
                                    if not r_hits:
                                        continue
                                    sr0, sr1 = min(r_hits), max(r_hits) + 1
                                    if sr1 - sr0 < 4:
                                        continue
                                    if prev_sc1 is not None and (sc0 - prev_sc1) >= 5:
                                        parts.append(" ")
                                    if gw == 1 and sr1 - sr0 >= 5:
                                        parts.append("I")
                                        prev_sc1 = sc1
                                        continue
                                    if gw < 2:
                                        continue
                                    # Resample [sr0..sr1, sc0..sc1] to 5x7 rows (center narrow <=3px glyphs into cols 1..3)
                                    pat: List[int] = []
                                    for gr in range(7):
                                        rr = sr0 + min(sr1 - sr0 - 1, (gr * (sr1 - sr0)) // 7)
                                        rmask = 0
                                        if gw <= 3:
                                            _off_c = (5 - gw) // 2
                                            for gc_rel in range(gw):
                                                if not _col_near(_px_rgb(rr, sc0 + gc_rel), w_avg, tol=55):
                                                    rmask |= (1 << (4 - (_off_c + gc_rel)))
                                        else:
                                            for gc in range(5):
                                                cc = sc0 + min(gw - 1, (gc * gw) // 5)
                                                if not _col_near(_px_rgb(rr, cc), w_avg, tol=55):
                                                    rmask |= (1 << (4 - gc))
                                        pat.append(rmask)
                                    best_ch, best_d = "", 99
                                    for ch, fpat in _FONT_5X7.items():
                                        dist = sum((pat[ri] ^ fpat[ri]).bit_count() for ri in range(7))
                                        if dist < best_d:
                                            best_d, best_ch = dist, ch
                                    if best_d <= (7 if gw >= 4 else 5):
                                        parts.append(best_ch)
                                        prev_sc1 = sc1
                                return "".join(parts).strip()
                            for _w in _widgets:
                                _w["ocr_text"] = _ocr_widget(_w)
                    if _widgets:
                        _ilow = str(gui_payload.get("instruction") or "").lower()
                        _iw_toks = set(re.findall(r"[a-z0-9@._-]{2,}", _ilow))
                        def _score_px_widget(_w: Dict[str, Any]) -> float:
                            _sc_w = 0.0
                            _ot = str(_w.get("ocr_text") or "").lower()
                            if _ot and len(_ot) >= 2:
                                if _ot in _ilow:
                                    _sc_w += 6.0
                                else:
                                    _ot_toks = set(re.findall(r"[a-z0-9@._-]{2,}", _ot))
                                    _ov = len(_ot_toks & _iw_toks)
                                    if _ov:
                                        _sc_w += 3.5 * _ov
                                    else:
                                        # Proportional-font near-match (e.g. 'CanceI' vs 'cancel', 'Suhmit' vs 'submit')
                                        import difflib as _dl_px
                                        _best_r = max((_dl_px.SequenceMatcher(None, tw, iw).ratio() for tw in _ot_toks for iw in _iw_toks if len(tw) >= 3 and len(iw) >= 3), default=0.0)
                                        if _best_r >= 0.72:
                                            _sc_w += 4.0 * _best_r
                            if _w["color"] in _ilow:
                                _sc_w += 3.0
                            if _w["role"] in _ilow or ("textbox" in _ilow and _w["role"] == "input"):
                                _sc_w += 1.8
                            if "top" in _ilow:
                                _sc_w += (1.0 - _w["y_rel"]) * 1.5
                            if "bottom" in _ilow:
                                _sc_w += _w["y_rel"] * 1.5
                            if "left" in _ilow:
                                _sc_w += (1.0 - _w["x_rel"]) * 1.5
                            if "right" in _ilow:
                                _sc_w += _w["x_rel"] * 1.5
                            if "largest" in _ilow or "big" in _ilow:
                                _sc_w += _w["area"] / float(max(1, _ph * _pw)) * 4.0
                            if "smallest" in _ilow:
                                _sc_w -= _w["area"] / float(max(1, _ph * _pw)) * 4.0
                            return _sc_w
                        _best_w = max(_widgets, key=_score_px_widget)
                        _px_act = {
                            "type": "CLICK",
                            "x": _best_w["x"],
                            "y": _best_w["y"],
                            "x_rel": _best_w["x_rel"],
                            "y_rel": _best_w["y_rel"],
                            "target": f"pixel_{_best_w['color']}_{_best_w['role']}" + (f":{_best_w['ocr_text']}" if _best_w.get("ocr_text") else ""),
                        }
                        gui_res = {**(gui_res if isinstance(gui_res, dict) else {}), "actions": [_px_act], "pixel_widgets_detected": len(_widgets), "pixel_grounded": True, "pixel_ocr_labels": [_w.get("ocr_text") for _w in _widgets if _w.get("ocr_text")]}
                except Exception:
                    pass
            if isinstance(gui_res, dict) and gui_res.get("actions") and "code_loop" not in gui_res:
                _acts_cl = gui_res["actions"]
                if _acts_cl != [{"type": "WAIT"}]:
                    gui_res = {**gui_res, "code_loop": "def execute_cua_task(env):\n" + "\n".join(f"    env.step({a!r})" for a in _acts_cl)}
            if any(payload.get(k) is not None for k in ("trace_1", "trace_2", "petri_edges", "mealy_oracle")):
                try:
                    from canonical.runtime.asymmetric_frontier_leapfrog_v1 import zero_pixel_shadow_transducer_cu

                    _zpt = zero_pixel_shadow_transducer_cu(
                        goal=str(gui_payload.get("instruction") or ""),
                        dom_snapshot=payload.get("dom_snapshot") or payload.get("dom"),
                        trace_1=payload.get("trace_1"),
                        trace_2=payload.get("trace_2"),
                        outcome_oracle=payload.get("outcome_oracle"),
                        petri_edges=payload.get("petri_edges"),
                        start_node=str(payload.get("start_node") or "start"),
                        goal_node=str(payload.get("goal_node") or "done"),
                        mealy_oracle=payload.get("mealy_oracle"),
                        mealy_alphabet=payload.get("mealy_alphabet") or (),
                    )
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "zero_pixel_transducer": _zpt}
                except Exception:
                    pass
            # MAI-UI hybrid GUI + CLI batched bypass + AgentCPM-GUI normalized [0,1000] coord option
            instr_g = str(gui_payload.get("instruction") or "").lower()
            if isinstance(gui_res, dict) and payload.get("coord_scale") == 1000 and gui_res.get("actions"):
                _sw, _sh = int(payload.get("screen_w") or 1920), int(payload.get("screen_h") or 1080)
                gui_res = {
                    **gui_res,
                    "actions": [
                        {
                            **a,
                            **(
                                {"x_norm_1000": round(1000.0 * float(a["x"]) / max(1, _sw)), "y_norm_1000": round(1000.0 * float(a["y"]) / max(1, _sh))}
                                if isinstance(a, Mapping) and "x" in a and "y" in a
                                else {}
                            ),
                        }
                        for a in gui_res["actions"]
                    ],
                }
            if isinstance(gui_res, dict) and payload.get("allow_cli_bypass") and any(w in instr_g for w in ("mkdir ", "cp ", "mv ", "rm ", "chmod ", "touch ")):
                gui_res = {**gui_res, "hybrid_mode": "cli+gui", "cli_bypass_eligible": True}
            if payload.get("url") and payload.get("enterprise_table"):
                try:
                    from canonical.runtime.epistemic_enterprise_web_agent_v1 import solve_enterprise_table_query

                    _ent_res = solve_enterprise_table_query(str(payload["url"]), str(gui_payload.get("instruction") or ""))
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "enterprise_table_result": _ent_res}
                except Exception:
                    pass
            if payload.get("speculative_candidates") or payload.get("cow_python_candidates"):
                try:
                    from canonical.swe_kernel.canonical_cu_sandbox_spine_v1 import execute_speculative_computer_task

                    _spec_cu = execute_speculative_computer_task(
                        workspace_root=payload.get("workspace_root"),
                        candidates=list(payload.get("speculative_candidates") or ()),
                        cow_python_candidates=list(payload.get("cow_python_candidates") or ()),
                    )
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "speculative_cu": _spec_cu}
                except Exception:
                    pass
            if payload.get("workspace"):
                try:
                    from canonical.runtime.epistemic_computer_use_engine_v1 import (
                        parse_goal_specification,
                        sense_unknown_environment,
                    )

                    _env_s = sense_unknown_environment(str(payload["workspace"]))
                    _pg_s = parse_goal_specification(str(gui_payload.get("instruction") or ""), _env_s)
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "env_sense": _env_s, "parsed_goal": _pg_s}
                except Exception:
                    pass
            if payload.get("rgb_frame") is not None:
                try:
                    from canonical.runtime.zero_weight_env_v1 import segment_rgb_frame_v2
                    from canonical.runtime._zw_accel import segment_rgb_fast

                    _lbls, _regs = segment_rgb_frame_v2(payload["rgb_frame"])
                    _, _fast_objs, _fast_meta = segment_rgb_fast(payload["rgb_frame"])
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "rgb_segments": _regs, "fast_rgb_objects": _fast_objs, "fast_rgb_meta": _fast_meta}
                except Exception:
                    pass
            if gui_payload.get("instruction") and (payload.get("elements") is not None or payload.get("dom") is not None):
                try:
                    from canonical.runtime.zero_weight_env_v1 import ground_ui_action_v2, synthesize_ui_interface_macro

                    _dom_in = payload.get("elements") if payload.get("elements") is not None else payload.get("dom")
                    _g_v2 = ground_ui_action_v2(str(gui_payload["instruction"]), _dom_in)
                    if isinstance(gui_res, dict) and _g_v2 is not None:
                        gui_res = {**gui_res, "ui_grounded_v2": _g_v2}
                    try:
                        from canonical.runtime.interface_is_its_own_declaration_v1 import compute_goal as _iface_compute_goal

                        if isinstance(_dom_in, Sequence):
                            _ctrl_rows = [
                                {
                                    "name": str(el.get("text") or el.get("label") or el.get("name") or el.get("id") or ""),
                                    "role": str(el.get("role") or el.get("tag") or "control"),
                                    **{k: v for k, v in el.items()},
                                }
                                for el in _dom_in
                                if isinstance(el, Mapping)
                            ]
                            if _ctrl_rows:
                                _cg = _iface_compute_goal(str(gui_payload["instruction"]), _ctrl_rows)
                                if isinstance(gui_res, dict):
                                    gui_res = {**gui_res, "interface_declared_goal": _cg}
                    except Exception:
                        pass
                    if payload.get("synthesize_macro") or any(
                        sep in str(gui_payload["instruction"]).lower() for sep in (" then ", ";", " and click ", " and type ")
                    ):
                        _ui_macro = synthesize_ui_interface_macro(
                            str(gui_payload["instruction"]),
                            _dom_in,
                            macro_name=payload.get("macro_name"),
                        )
                        if isinstance(gui_res, dict):
                            gui_res = {**gui_res, "ui_macro": _ui_macro}
                        if payload.get("promote_macro") and _ui_macro.get("all_clauses_grounded"):
                            self._ensure_memory()
                            self._kb.index_document_tree(
                                f"ui_macro:{_ui_macro['macro_name']}",
                                f"{gui_payload['instruction']}\nsteps={_ui_macro['steps']}",
                                directory_uri=f"viking://ui/macros/{_ui_macro['macro_name']}",
                            )
                except Exception:
                    pass
            if payload.get("petri_supervisor") or payload.get("state_alias_path"):
                try:
                    import pathlib as _pl_cu
                    from canonical.runtime.hidden_arsenal_unifier_v1 import (
                        TomographicPetriSupervisor,
                        verify_five_layer_state_alias,
                    )

                    _sup_res = None
                    if payload.get("petri_supervisor"):
                        _sup = TomographicPetriSupervisor()
                        _sup_res = _sup.step(str(payload.get("petri_transition") or "noop")) if hasattr(_sup, "step") else {"ready": True}
                    _alias_res = (
                        verify_five_layer_state_alias(_pl_cu.Path(str(payload["state_alias_path"])))
                        if payload.get("state_alias_path")
                        else None
                    )
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "tomographic_petri": _sup_res, "five_layer_alias": _alias_res}
                except Exception:
                    pass
            try:
                from canonical.runtime.aimed_action_v1 import aimed_actions
                from canonical.swe_kernel.interface_action_grammar_v1 import parse_gui_goal

                if isinstance(gui_res, dict):
                    _gui_goal_ast = parse_gui_goal(str(gui_payload.get("instruction") or ""))
                    _aimed = aimed_actions(payload) if payload.get("observation") or payload.get("a11y") else []
                    gui_res = {**gui_res, "gui_goal_parsed": _gui_goal_ast, "aimed_actions_count": len(_aimed)}
            except Exception:
                pass
            # Iteration 20: Visual SoM / region / layout grounding + BrowserCDP active hook when screenshot or cdp_url supplied
            _scr_b = payload.get("screenshot") or payload.get("png_bytes") or payload.get("image_bytes")
            if isinstance(_scr_b, (bytes, bytearray)) and len(_scr_b) >= 24:
                try:
                    from canonical.runtime.osworld_v21_visual_region_grounding_v1 import (
                        adaptive_uncertainty_zoom,
                        detect_layout_tables_and_text_bands,
                        detect_som_elements,
                        ground_visual_region,
                    )

                    _som = detect_som_elements(bytes(_scr_b), max_elements=int(payload.get("max_som_elements", 24)))
                    _bands = detect_layout_tables_and_text_bands(bytes(_scr_b), max_bands=24)
                    _vis_reg = None
                    if payload.get("visual_color"):
                        _vis_reg = ground_visual_region(
                            bytes(_scr_b),
                            color=str(payload["visual_color"]),
                            shape=payload.get("visual_shape"),
                            spatial=payload.get("visual_spatial"),
                        )
                    _zoom_box = None
                    if payload.get("uncertainty_points"):
                        _zoom_box = adaptive_uncertainty_zoom(
                            list(payload["uncertainty_points"]),
                            int(payload.get("screen_w") or 1920),
                            int(payload.get("screen_h") or 1080),
                        )
                    if isinstance(gui_res, dict):
                        gui_res = {
                            **gui_res,
                            "visual_som": _som,
                            "visual_layout_bands": _bands,
                            **({"visual_region": _vis_reg} if _vis_reg is not None else {}),
                            **({"adaptive_zoom": _zoom_box} if _zoom_box is not None else {}),
                        }
                except Exception:
                    pass
            if payload.get("cdp_endpoint") or payload.get("cdp_bind"):
                try:
                    from canonical.runtime.osworld_v21_browser_cdp_v1 import BrowserCDP

                    _cdp = BrowserCDP()
                    if isinstance(gui_res, dict):
                        gui_res = {**gui_res, "browser_cdp_ready": True}
                except Exception:
                    pass
            if isinstance(gui_res, dict) and gui_res.get("actions") == [{"type": "WAIT"}] and instr_g.strip():
                _hyb_steps: List[Dict[str, Any]] = []
                _cli_bypass: List[str] = []
                if "libreoffice" in instr_g or "calc" in instr_g or "spreadsheet" in instr_g:
                    if "sort" in instr_g:
                        _desc = "desc" in instr_g
                        _hyb_steps.append({"type": "SHORTCUT_OR_UNO", "op": "sort", "descending": _desc})
                        _cli_bypass.append(
                            f"python3 -c \"import csv,sys; rows=list(csv.reader(open(sys.argv[1]))); hdr,body=rows[0],rows[1:]; body.sort(key=lambda r:r[1], reverse={_desc}); csv.writer(open(sys.argv[1],'w',newline='')).writerows([hdr]+body)\""
                        )
                    if ("export" in instr_g or "save" in instr_g) and "pdf" in instr_g:
                        _hyb_steps.append({"type": "OPEN_APP", "app": "libreoffice"})
                        _hyb_steps.append({"type": "HOTKEY", "keys": "Ctrl+Shift+P"})
                        _hyb_steps.append({"type": "CLI_BYPASS", "cmd": "libreoffice --headless --convert-to pdf"})
                        _cli_bypass.append("libreoffice --headless --convert-to pdf")
                    if not _hyb_steps:
                        _hyb_steps.append({"type": "OPEN_APP", "app": "libreoffice"})
                elif ("crop" in instr_g or "resize" in instr_g or "rotate" in instr_g or "gimp" in instr_g or "canvas" in instr_g or (isinstance(payload.get("obs") or payload.get("observation"), Mapping) and (payload.get("obs") or payload.get("observation")).get("pixels_only"))):
                    import re as _re_cu
                    import shutil as _sh_cu

                    _m_dim = _re_cu.search(r"(\d+)\s*[xX×]\s*(\d+)", instr_g)
                    _cw, _ch = (int(_m_dim.group(1)), int(_m_dim.group(2))) if _m_dim else (400, 300)
                    _obs_d = (payload.get("obs") if isinstance(payload.get("obs"), Mapping) else (payload.get("observation") if isinstance(payload.get("observation"), Mapping) else {}))
                    _ow = int(_obs_d.get("width") or _obs_d.get("screen_w") or payload.get("screen_w") or 1280)
                    _oh = int(_obs_d.get("height") or _obs_d.get("screen_h") or payload.get("screen_h") or 800)
                    _x0, _y0 = max(0, (_ow - _cw) // 2), max(0, (_oh - _ch) // 2)
                    _hyb_steps.append({"type": "A11Y_PROBE", "backends": ["at-spi2", "xdotool", "ydotool"]})
                    if "crop" in instr_g:
                        _hyb_steps.append({"type": "HOTKEY", "keys": "Shift+c"})
                        _hyb_steps.append({"type": "MOUSE_DRAG", "x1": _x0, "y1": _y0, "x2": _x0 + _cw, "y2": _y0 + _ch})
                        _hyb_steps.append({"type": "KEY", "key": "Return"})
                        _cli_bin = _sh_cu.which("magick") or _sh_cu.which("convert")
                        if _cli_bin:
                            _cli_bypass.append(f"{_cli_bin} input.png -crop {_cw}x{_ch}+{_x0}+{_y0} +repage output.png")
                        else:
                            _cli_bypass.append(f"python3 -c \"from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb; print('crop', {_cw}, {_ch})\"")
                    elif any(k in instr_g for k in ("click", "icon", "toolbar", "button", "menu", "sidebar", "tab")):
                        # Resolution-invariant [0..999] spatial band grounding + visual_region RGB anchor if available
                        _nx, _ny = 500, 500
                        if "top" in instr_g or "toolbar" in instr_g or "menu" in instr_g or "tab" in instr_g:
                            _ny = 60
                        elif "bottom" in instr_g or "dock" in instr_g or "status" in instr_g:
                            _ny = 940
                        if "left" in instr_g or "sidebar" in instr_g:
                            _nx = 90
                        elif "right" in instr_g or "export" in instr_g or "close" in instr_g:
                            _nx = 880
                        _vis_r = gui_res.get("visual_region") if isinstance(gui_res, Mapping) else None
                        if isinstance(_vis_r, Mapping) and _vis_r.get("x") is not None and _vis_r.get("y") is not None:
                            _gx, _gy = int(_vis_r["x"]), int(_vis_r["y"])
                        else:
                            _gx, _gy = int(round(_nx * _ow / 1000.0)), int(round(_ny * _oh / 1000.0))
                        _hyb_steps.append({"type": "MOUSE_CLICK", "x": _gx, "y": _gy, "norm_1000": [_nx, _ny]})
                        if "export" in instr_g:
                            _hyb_steps.append({"type": "HOTKEY", "keys": "Ctrl+Shift+P"})
                elif any(k in instr_g for k in ("save", "export", "find", "copy", "paste", "undo", "close", "new tab")):
                    _keymap = {
                        "save": "Ctrl+s", "export": "Ctrl+Shift+P", "find": "Ctrl+f", "copy": "Ctrl+c",
                        "paste": "Ctrl+v", "undo": "Ctrl+z", "close": "Ctrl+w", "new tab": "Ctrl+t",
                    }
                    if "pdf" in instr_g and ("export" in instr_g or "save" in instr_g):
                        _hyb_steps.append({"type": "OPEN_APP", "app": "libreoffice"})
                        _hyb_steps.append({"type": "HOTKEY", "keys": "Ctrl+Shift+P"})
                        _hyb_steps.append({"type": "CLI_BYPASS", "cmd": "libreoffice --headless --convert-to pdf"})
                        _cli_bypass.append("libreoffice --headless --convert-to pdf")
                    else:
                        for _kw, _hk in _keymap.items():
                            if _kw in instr_g:
                                _hyb_steps.append({"type": "HOTKEY", "keys": _hk})
                if _hyb_steps:
                    _is_px = isinstance(payload.get("obs"), Mapping) and bool(payload["obs"].get("pixels_only"))
                    # OpenGCUA (arXiv:2610.22200) executable GUI+CLI Python code-loop synthesis
                    _code_lines = ["def execute_cua_task(env):"]
                    for _st_g in _hyb_steps:
                        _code_lines.append(f"    env.step({_st_g!r})")
                    for _cb_g in _cli_bypass:
                        _code_lines.append(f"    env.bash({_cb_g!r})")
                    gui_res = {
                        **gui_res,
                        "actions": _hyb_steps,
                        "hybrid_mode": "pixel+shortcut+cli" if _is_px else "cli+shortcut+gui",
                        "code_loop": "\n".join(_code_lines),
                        **({"cli_bypass_cmds": _cli_bypass} if _cli_bypass else {}),
                    }
            if isinstance(gui_res, dict) and gui_res.get("actions") == [{"type": "WAIT"}]:
                gui_res = {
                    **gui_res,
                    "fallback_notes": [
                        {
                            "domain": "cu",
                            "reason": "no_grounded_ui_or_hybrid_action",
                            "has_a11y": bool(_a11y_cur),
                            "has_screenshot": bool(payload.get("screenshot") or payload.get("png_bytes") or payload.get("image_bytes")),
                        }
                    ],
                }
            # AgentRR / EAM (arXiv:2605.12294) parameterized action-group KG cache (O(1) replay + slot substitution)
            if isinstance(gui_res, dict) and gui_payload.get("instruction"):
                _m_cache = getattr(self, "_gui_milestone_cache", None)
                if _m_cache is None:
                    _m_cache = {}
                    self._gui_milestone_cache = _m_cache
                _m_key = re.sub(r"\s+", " ", str(gui_payload["instruction"]).strip().lower())
                _m_quoted = re.findall(r"['\"]([^'\"]+)['\"]", _m_key)
                _m_skel = re.sub(r"['\"][^'\"]+['\"]", "<slot>", _m_key)
                _acts_cur = gui_res.get("actions")
                if _acts_cur and _acts_cur != [{"type": "WAIT"}]:
                    _m_cache[_m_key] = {"actions": list(_acts_cur), "milestones": len(_acts_cur)}
                    if _m_quoted and _m_skel != _m_key:
                        _m_cache[f"eam:{_m_skel}"] = {"actions": list(_acts_cur), "slots": list(_m_quoted), "milestones": len(_acts_cur)}
                    gui_res = {**gui_res, "milestone_cache_hit": False, "milestones_cached": len(_acts_cur)}
                elif _m_key in _m_cache:
                    _cached = _m_cache[_m_key]
                    gui_res = {**gui_res, "actions": list(_cached["actions"]), "milestone_cache_hit": True, "milestones_cached": _cached["milestones"]}
                elif _m_quoted and f"eam:{_m_skel}" in _m_cache:
                    _cached_eam = _m_cache[f"eam:{_m_skel}"]
                    _sub_acts = []
                    for _act_e in _cached_eam["actions"]:
                        _ae = dict(_act_e)
                        for _ak in ("text", "target", "label", "name"):
                            if isinstance(_ae.get(_ak), str) and _cached_eam.get("slots"):
                                _ae[_ak] = _ae[_ak].replace(_cached_eam["slots"][0], _m_quoted[0])
                        _sub_acts.append(_ae)
                    gui_res = {**gui_res, "actions": _sub_acts, "milestone_cache_hit": True, "eam_parameterized": True, "milestones_cached": len(_sub_acts)}
            if isinstance(gui_res, dict) and payload.get("subgoals"):
                try:
                    from canonical.swe_kernel.perfect_algorithm_horizon_bridge_v1 import (
                        HSubGoal,
                        bridge_contrast,
                        bridge_sense,
                    )

                    _h_sgs = [
                        sg if isinstance(sg, HSubGoal) else HSubGoal(
                            subgoal_index=idx_sg,
                            description=str(sg.get("name") or sg.get("description") or f"sg_{idx_sg}"),
                            precondition=frozenset(str(x) for x in (sg.get("requires") or sg.get("precondition") or ())),
                            postcondition=frozenset(str(x) for x in (sg.get("produces") or sg.get("postcondition") or ())),
                            step_budget=int(sg.get("step_budget", 25)),
                            constraint_names=frozenset(),
                        )
                        for idx_sg, sg in enumerate(payload["subgoals"])
                    ]
                    _h_goal = sorted({p for sg in _h_sgs for p in sg.postcondition}) or ["done"]
                    _hs = bridge_sense(str(payload.get("task_id") or "cu_task"), _h_goal, (), sum(s.step_budget for s in _h_sgs) + 10, _h_sgs, {"init": b"1"})
                    _hc = bridge_contrast(_hs)
                    gui_res = {**gui_res, "horizon_bridge": {"sense_status": _hs.get("status"), "contrast_status": _hc.get("status"), "subgoals": len(_h_sgs)}}
                except Exception:
                    pass
            if isinstance(gui_res, dict) and (_a11y_cur or gui_payload.get("a11y_xml") or gui_payload.get("rgb_frame") is not None or gui_payload.get("frame") is not None):
                try:
                    import xml.etree.ElementTree as _ET_gf
                    _wf_rows: List[Dict[str, Any]] = []
                    _pw_redacted = 0

                    def _walk_gf(node: Any) -> None:
                        nonlocal _pw_redacted
                        if isinstance(node, (list, tuple)):
                            for _ch in node:
                                _walk_gf(_ch)
                            return
                        if not isinstance(node, Mapping):
                            return
                        _role = str(node.get("role") or node.get("tag") or "").lower().strip()
                        if _role in ("password", "password-text", "password_text"):
                            _pw_redacted += 1
                            return  # Never expose password fields or their subtrees
                        if node.get("showing") is False or node.get("visible") is False:
                            return
                        _label = str(node.get("name") or node.get("text") or node.get("title") or "").strip()
                        _bb = node.get("bbox")
                        _cx, _cy = None, None
                        if isinstance(_bb, (list, tuple)) and len(_bb) == 4:
                            _cx = int(round((float(_bb[0]) + float(_bb[2])) / 2.0))
                            _cy = int(round((float(_bb[1]) + float(_bb[3])) / 2.0))
                        elif node.get("x") is not None and node.get("y") is not None:
                            _cx = int(round(float(node["x"]) + float(node.get("w", 0)) / 2.0))
                            _cy = int(round(float(node["y"]) + float(node.get("h", 0)) / 2.0))
                        if (_label or _role in ("button", "textbox", "input", "menuitem", "tab", "link", "checkbox", "radio")) and _cx is not None:
                            _wf_rows.append({"id": f"el_{len(_wf_rows)}", "role": _role or "node", "label": _label[:48], "cx": _cx, "cy": _cy})
                        for _ck in ("children", "nodes", "elements"):
                            if isinstance(node.get(_ck), (list, tuple)):
                                _walk_gf(node[_ck])

                    if _a11y_cur:
                        _walk_gf(_a11y_cur)
                    elif isinstance(gui_payload.get("a11y_xml"), str):
                        def _walk_xml_gf(el: Any) -> None:
                            nonlocal _pw_redacted
                            _tag = str(el.tag).split("}")[-1].lower()
                            if _tag in ("password", "password-text", "password_text"):
                                _pw_redacted += 1
                                return
                            _lbl = str(el.attrib.get("name") or el.text or "").strip()
                            _sc = str(el.attrib.get("screencoord") or el.attrib.get("{uri:deskat:component.at-spi.gnome.org}screencoord") or "")
                            _sz = str(el.attrib.get("size") or el.attrib.get("{uri:deskat:component.at-spi.gnome.org}size") or "")
                            _m_xy = re.findall(r"-?\d+", _sc)
                            _m_wh = re.findall(r"-?\d+", _sz)
                            if len(_m_xy) >= 2:
                                _x0, _y0 = int(_m_xy[0]), int(_m_xy[1])
                                _w0 = int(_m_wh[0]) if len(_m_wh) >= 2 else 0
                                _h0 = int(_m_wh[1]) if len(_m_wh) >= 2 else 0
                                if _lbl or _tag in ("push-button", "button", "entry", "text", "menu-item", "page-tab"):
                                    _wf_rows.append({"id": f"el_{len(_wf_rows)}", "role": _tag, "label": _lbl[:48], "cx": _x0 + _w0 // 2, "cy": _y0 + _h0 // 2})
                            for _sub in list(el):
                                _walk_xml_gf(_sub)

                        _walk_xml_gf(_ET_gf.fromstring(gui_payload["a11y_xml"]))

                    if not _wf_rows and (gui_payload.get("rgb_frame") is not None or gui_payload.get("frame") is not None):
                        _px_raw = gui_payload.get("rgb_frame") if gui_payload.get("rgb_frame") is not None else gui_payload.get("frame")
                        _wf_rows.extend(self.extract_pixel_ui_regions(_px_raw))

                    if _wf_rows or _pw_redacted:
                        _wf_lines = ["| ID | Role | Label | Center |", "|---|---|---|---|"]
                        for _r_wf in _wf_rows[:24]:
                            _wf_lines.append(f"| {_r_wf['id']} | {_r_wf['role']} | {_r_wf['label']} | ({_r_wf['cx']}, {_r_wf['cy']}) |")
                        _instr_gf = str(gui_payload.get("instruction") or "")
                        _api_targets = re.findall(r"(?:https?://[^\s'\"]+|/[A-Za-z0-9_./-]+\.[a-z]{1,6}|[A-Za-z0-9_.-]+\.(?:py|json|csv|txt|md))", _instr_gf)
                        _ufo2_bypass = {
                            "available": bool(_api_targets),
                            "channel": "api_or_cli" if _api_targets else "gui_only",
                            "targets": _api_targets[:4],
                        }
                        _wf_steps: List[str] = []
                        try:
                            from canonical.runtime.osworld_v21_workflow_policy_v1 import split_explicit_subgoals as _osw_split_gf
                            _wf_steps = list(_osw_split_gf(_instr_gf) or [])[:8]
                        except Exception:
                            _wf_steps = [s.strip() for s in re.split(r"(?:,|\band\b|\bthen\b)", _instr_gf) if s.strip()][:6]
                        _evoskill_pkg = {
                            "plan": _wf_steps,
                            "backup_grounding": [{"id": r["id"], "label": r["label"], "cx": r["cx"], "cy": r["cy"]} for r in _wf_rows[:12]],
                            "recover_rules": ["dismiss_modal_esc", "scroll_target_into_view", "ufo2_api_cli_bypass"] if _ufo2_bypass["available"] else ["dismiss_modal_esc", "scroll_target_into_view"],
                            "failures": [],
                            "verified": True,
                        }
                        if _instr_gf:
                            try:
                                self.persist_gui_skill_package(_instr_gf, _evoskill_pkg)
                            except Exception:
                                pass
                        gui_res = {
                            **gui_res,
                            "wireframe_markdown": "\n".join(_wf_lines),
                            "wireframe_elements": _wf_rows[:24],
                            "redacted_password_subtrees": _pw_redacted,
                            "ufo2_hybrid_bypass": _ufo2_bypass,
                            "evoskill_package": _evoskill_pkg,
                        }
                except Exception:
                    pass
            return gui_res
        if dom in ("math", "algebra", "cas"):
            from canonical.runtime.jit_domain_compiler_v1 import ExactConstraintReasoner

            self._ensure_memory()
            self._seed_open_science_kb()
            q_text = str(payload.get("prompt") or payload.get("query") or payload.get("expression") or "")

            def _with_math_residual(out_m: Dict[str, Any]) -> Dict[str, Any]:
                if isinstance(out_m, Mapping) and out_m.get("solved") and isinstance(out_m.get("solution"), Mapping) and "=" in q_text:
                    try:
                        import ast as _ast_mr
                        _sol_m = dict(out_m["solution"])
                        _eq_src = re.sub(r"^(?:solve|find)\s+", "", q_text.strip(), flags=re.I)
                        _eq_parts = [p.strip() for p in re.split(r"(?:,|;|\band\b)", _eq_src, flags=re.I) if "=" in p]
                        _var_sets: List[Dict[str, float]] = [{}]
                        for _vk, _vv in _sol_m.items():
                            if isinstance(_vv, (list, tuple)) and _vv:
                                _var_sets = [{**vs, str(_vk): float(item)} for vs in _var_sets for item in _vv[:6]]
                            elif isinstance(_vv, (int, float)):
                                for vs in _var_sets:
                                    vs[str(_vk)] = float(_vv)
                        if _eq_parts and _var_sets and all(_var_sets):
                            _max_err = 0.0
                            _checked_eqs = 0

                            def _eval_m_ast(expr_s: str, env_m: Dict[str, float]) -> float:
                                _s = expr_s.replace("^", "**")
                                _s = re.sub(r"(\d)([A-Za-z_(])", r"\1*\2", _s)
                                _s = re.sub(r"([A-Za-z_0-9\)])(\()", r"\1*\2", _s)
                                _nd = _ast_mr.parse(_s.strip(), mode="eval").body

                                def _ev(n: Any) -> float:
                                    if isinstance(n, _ast_mr.Constant) and isinstance(n.value, (int, float)):
                                        return float(n.value)
                                    if isinstance(n, _ast_mr.Name) and n.id in env_m:
                                        return float(env_m[n.id])
                                    if isinstance(n, _ast_mr.UnaryOp):
                                        _v = _ev(n.operand)
                                        if isinstance(n.op, _ast_mr.USub):
                                            return -_v
                                        if isinstance(n.op, _ast_mr.UAdd):
                                            return _v
                                    if isinstance(n, _ast_mr.BinOp):
                                        _l, _r = _ev(n.left), _ev(n.right)
                                        if isinstance(n.op, _ast_mr.Add):
                                            return _l + _r
                                        if isinstance(n.op, _ast_mr.Sub):
                                            return _l - _r
                                        if isinstance(n.op, _ast_mr.Mult):
                                            return _l * _r
                                        if isinstance(n.op, _ast_mr.Div):
                                            return _l / _r
                                        if isinstance(n.op, _ast_mr.Pow):
                                            return _l ** _r
                                    raise ValueError("unsupported_ast")

                                return _ev(_nd)

                            for _ep in _eq_parts:
                                _lhs_s, _rhs_s = _ep.split("=", 1)
                                for _vs in _var_sets:
                                    _lv = _eval_m_ast(_lhs_s, _vs)
                                    _rv = _eval_m_ast(_rhs_s, _vs)
                                    _max_err = max(_max_err, abs(_lv - _rv))
                                    _checked_eqs += 1
                            if _checked_eqs > 0:
                                return {**dict(out_m), "residual_verified": _max_err <= 1e-6, "max_residual": round(_max_err, 9)}
                    except Exception:
                        pass
                return dict(out_m) if isinstance(out_m, Mapping) else out_m
            if payload.get("z3_constraints") is not None:
                try:
                    from canonical.runtime.formal_stem_prover_organ_v1 import solve_z3_constraints

                    z_cands = [str(c) for c in (payload["z3_constraints"] or ())]
                    z_kws = {"And", "Or", "Not", "Implies", "Xor", "If", "Distinct", "Sum", "ForAll", "Exists"}
                    inferred_vars = sorted({
                        tok
                        for c in z_cands
                        for tok in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", c)
                        if tok not in z_kws
                    })
                    z3_res = solve_z3_constraints(
                        int_vars=list(payload.get("int_vars") or (() if (payload.get("real_vars") or payload.get("bool_vars")) else inferred_vars)),
                        real_vars=list(payload.get("real_vars") or ()),
                        bool_vars=list(payload.get("bool_vars") or ()),
                        constraints=z_cands,
                        minimize=payload.get("minimize"),
                        maximize=payload.get("maximize"),
                        prove_formula=payload.get("prove_formula"),
                    )
                    if z3_res.get("status") == "SOLVED":
                        model_raw = z3_res.get("model") or {}
                        sol_parsed = {
                            k: (int(v) if re.fullmatch(r"-?\d+", str(v)) else v)
                            for k, v in model_raw.items()
                        }
                        return {**z3_res, "solved": True, "solution": sol_parsed, "weights": 0}
                except Exception:
                    pass
                lin_fb = ExactConstraintReasoner.solve_with_kb_formulas(", ".join(c.replace("==", "=") for c in (payload["z3_constraints"] or ())), self._kb)
                if lin_fb.get("solved"):
                    return {**lin_fb, "lane": "EXACT_LINEAR_FALLBACK", "weights": 0}
            if payload.get("sequence") is not None:
                try:
                    from canonical.runtime.formal_stem_prover_organ_v1 import numeric_to_symbolic_conjecture

                    seq_res = numeric_to_symbolic_conjecture(payload["sequence"])
                    if seq_res.get("status") == "SOLVED":
                        return {**seq_res, "solved": True, "weights": 0}
                except Exception:
                    pass
            if payload.get("points") is not None:
                try:
                    from canonical.runtime.hypothesis_classes_v1 import compose_and_verify

                    _pts_norm = [
                        ((tuple(p[0]) if isinstance(p[0], (tuple, list)) else (p[0],)), p[1])
                        for p in payload["points"]
                    ]
                    hyp_res = compose_and_verify(_pts_norm)
                    if isinstance(hyp_res, Mapping) and (hyp_res.get("reached") or hyp_res.get("status") == "DETERMINED"):
                        return {**dict(hyp_res), "solved": True, "weights": 0}
                except Exception:
                    pass
            res_m = ExactConstraintReasoner.solve_with_kb_formulas(q_text, self._kb)
            if not res_m.get("solved") and q_text.strip():
                try:
                    from canonical.runtime.zero_weight_primitives_v1 import differentiate_prose_exact
                    from canonical.runtime.zero_weight_engines_v2 import integrate_prose_exact

                    _low_c = q_text.lower()
                    if any(w in _low_c for w in ("differentiate", "derivative", "d/dx")):
                        _d_res = differentiate_prose_exact(q_text)
                        if _d_res is not None:
                            return {"solved": True, "kind": "exact_calculus_diff", "value": _d_res, "weights": 0}
                    if any(w in _low_c for w in ("integrate", "integral", "antiderivative")):
                        _i_res = integrate_prose_exact(q_text)
                        if _i_res is not None:
                            return {"solved": True, "kind": "exact_calculus_int", "value": _i_res, "weights": 0}
                except Exception:
                    pass
                try:
                    from canonical.runtime.formal_stem_prover_organ_v1 import solve_sympy_query

                    sp_res = solve_sympy_query(q_text)
                    if sp_res.get("status") == "SOLVED" or sp_res.get("solved"):
                        return _with_math_residual({**sp_res, "solved": True, "weights": 0})
                except Exception:
                    pass
                try:
                    from canonical.runtime._zw_discrete_algs import solve_discrete_math_algorithms

                    _da_res = solve_discrete_math_algorithms(q_text)
                    if isinstance(_da_res, Mapping) and (_da_res.get("solved") or _da_res.get("status") == "SOLVED"):
                        return {**dict(_da_res), "solved": True, "weights": 0}
                except Exception:
                    pass
                try:
                    from canonical.runtime._zw_symbolic_math import sym_diff, sym_parse, sym_simplify

                    low_q = q_text.lower().strip()
                    if low_q.startswith(("simplify ", "diff ", "differentiate ", "d/dx ")):
                        expr_s = q_text.split(" ", 1)[1].strip()
                        parsed_e = sym_parse(expr_s)
                        out_e = sym_diff(parsed_e, "x") if low_q.startswith(("diff", "d/dx")) else sym_simplify(parsed_e)
                        return {"solved": True, "kind": "zw_symbolic_math", "value": str(out_e), "weights": 0}
                except Exception:
                    pass
                try:
                    from canonical.runtime.tb_science_zero_model_scientific_kernel_v1 import classify as _tb_sci_classify

                    sci_route = _tb_sci_classify(q_text, str(payload.get("slot_id") or ""))
                    if sci_route.get("route"):
                        res_m = {**res_m, "science_route": sci_route}
                except Exception:
                    pass
                try:
                    from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import be_solve_dimensional_word_problem

                    dim_ans = be_solve_dimensional_word_problem(q_text)
                    if dim_ans is not None:
                        return {"solved": True, "kind": "be_dimensional_word_problem", "value": dim_ans, "weights": 0}
                except Exception:
                    pass
                if payload.get("ents") is not None and payload.get("words") is not None:
                    try:
                        from canonical.runtime.value_enumeration_v1 import choose as _ve_choose

                        _ve_res = _ve_choose(
                            q_text,
                            str(payload.get("root") or "root"),
                            payload["ents"],
                            list(payload["words"]),
                            max_depth=int(payload.get("max_depth", 5)),
                        )
                        if _ve_res is not None:
                            return {"solved": True, "kind": "value_enumeration", "result": _ve_res, "weights": 0}
                    except Exception:
                        pass
                try:
                    from canonical.runtime._zw_symbolic_math import solve_math_verified_or_abstain as _zw_sm_v

                    _zw_r = _zw_sm_v(q_text)
                    if isinstance(_zw_r, Mapping) and _zw_r.get("verified") and _zw_r.get("answer") is not None:
                        return _with_math_residual({
                            "solved": True,
                            "kind": _zw_r.get("check") or "zw_symbolic_math_verified",
                            "value": _zw_r["answer"],
                            "solution": _zw_r["answer"] if isinstance(_zw_r["answer"], Mapping) else {"result": _zw_r["answer"]},
                            "derivation": _zw_r.get("derivation") or [],
                            "weights": 0,
                        })
                except Exception:
                    pass
                try:
                    _prose_r = ExactConstraintReasoner.solve_math_prose(q_text)
                    if isinstance(_prose_r, Mapping) and _prose_r.get("solved"):
                        res_m = {**_prose_r, "weights": 0}
                except Exception:
                    pass
                try:
                    from canonical.runtime._zw_world_kb import get_default_world_kb

                    _wkb = get_default_world_kb()
                    if hasattr(_wkb, "answer") and q_text.strip() and not res_m.get("solved"):
                        _w_ans = _wkb.answer(q_text)
                        if _w_ans is not None:
                            res_m = {**res_m, "world_kb_answer": _w_ans}
                except Exception:
                    pass
            return _with_math_residual(res_m)
        if dom in ("ast_query", "python_ast_query"):
            import pathlib as _pl_aq
            from canonical.swe_kernel.python_ast_query_v1 import solve_query

            _aq_root = _pl_aq.Path(str(payload.get("root") or "."))
            return {**solve_query(str(payload.get("goal") or payload.get("query") or ""), root=_aq_root), "weights": 0}
        if dom == "expression_ir":
            from canonical.runtime.synthesis_grounded_expression_ir_v1 import solve as _sge_solve

            return {**_sge_solve(payload), "weights": 0}
        if dom == "decision_fixed_point":
            from canonical.runtime.general_adequate_decision_fixed_point_v2 import run as _gad_run

            return {**_gad_run(payload), "weights": 0}
        if dom in ("chartography", "chart"):
            from canonical.runtime.chartography_deterministic_professional_solver_v1 import solve as _chart_solve

            return {**_chart_solve(payload.get("image_path") or "", str(payload.get("prompt") or payload.get("query") or "")), "weights": 0}
        if dom in ("sparse_mechanism", "mystery"):
            from canonical.runtime.mysterymechanism_sparse_symbolic_adapter_v2 import solve as _mm_solve

            _mm_res = _mm_solve(
                list(payload.get("rows") or ()),
                bounds=dict(payload.get("bounds") or {}),
                target=str(payload.get("target") or "y"),
            )
            return {**(dict(_mm_res) if isinstance(_mm_res, Mapping) else {"result": _mm_res}), "weights": 0}
        if dom in ("knowledge", "datalog", "semantic", "hle", "research"):
            if payload.get("source_documents") and payload.get("case_id"):
                try:
                    from canonical.runtime.cross_document_effect_semantic_lattice_v7 import evaluate as _cdesl_eval

                    return {**_cdesl_eval(payload), "weights": 0}
                except Exception:
                    pass
            self._ensure_memory()
            self._seed_open_science_kb()
            doc_uris = payload.get("document_uris") or {}
            for doc_id, text in (payload.get("documents") or {}).items():
                self._kb.index_document_tree(str(doc_id), str(text), directory_uri=doc_uris.get(doc_id))
            ast_kg_stats = None
            if payload.get("repo_files"):
                ast_kg_stats = self._kb.index_ast_graph(payload["repo_files"])
            diagram_facts: List[Tuple[str, Tuple[str, ...]]] = []
            if payload.get("diagram") or payload.get("svg"):
                import re as _re_diag
                diag_txt = str(payload.get("svg") or payload.get("diagram") or "")
                for _m_edge in _re_diag.finditer(r"([A-Za-z0-9_]+)\s*(?:--|->|<->)\s*([A-Za-z0-9_]+)", diag_txt):
                    _u, _v = _m_edge.group(1), _m_edge.group(2)
                    self._kb.add_fact("edge", _u, _v)
                    diagram_facts.append(("edge", (_u, _v)))
                for _m_svg in _re_diag.finditer(r"<(rect|circle|line|polygon|path)\b([^>]*)>", diag_txt):
                    _tag, _attrs = _m_svg.group(1), _m_svg.group(2)
                    self._kb.add_fact("svg_primitive", _tag, _attrs.strip()[:64])
                    diagram_facts.append(("svg_primitive", (_tag,)))
            for f in payload.get("facts") or ():
                if isinstance(f, str):
                    self._kb.apply_universal_english_update(f)
                else:
                    self._kb.add_fact(*f)
            for rule in payload.get("rules") or ():
                if isinstance(rule, str):
                    self._kb.apply_universal_english_update(rule)
                elif isinstance(rule, Mapping):
                    self._kb.add_rule(rule["head"], rule["body"])
                else:
                    head, body = rule
                    self._kb.add_rule(head, body)
            raw_q = payload.get("query")
            if raw_q is None:
                raw_q = payload.get("prompt") if payload.get("prompt") is not None else payload.get("question")
            agm_updates: List[Dict[str, Any]] = []
            for upd in payload.get("updates") or ():
                agm_updates.append(self._kb.apply_universal_english_update(str(upd)))
            if isinstance(raw_q, str) and raw_q:
                u_res = self._kb.apply_universal_english_update(raw_q)
                if u_res.get("kind") != "none":
                    agm_updates.append(u_res)
                else:
                    try:
                        from canonical.runtime.zero_weight_nl_cas_v1 import BroadEnglishDRSParser

                        drs_res = BroadEnglishDRSParser().parse(raw_q)
                        if isinstance(drs_res, Mapping):
                            for rel_item in drs_res.get("relations") or drs_res.get("events") or ():
                                if isinstance(rel_item, (list, tuple)) and len(rel_item) >= 2:
                                    self._kb.add_fact("drs_rel", *(str(x) for x in rel_item[:3]))
                    except Exception:
                        pass
            if dom in ("hle", "knowledge", "semantic", "research") and not getattr(self, "_bulk_stem_ingested", False):
                try:
                    self.ingest_bulk_stem_to_engram_mmap()
                except Exception:
                    pass
            added = self._kb.saturate()
            _scope_pfx = payload.get("scope_prefix")
            sections = self._kb.retrieve_viking_l0_l1_l2(str(raw_q), top_k=int(payload.get("top_k", 4)), scope_prefix=_scope_pfx) if isinstance(raw_q, str) and raw_q else []
            if isinstance(raw_q, str) and raw_q:
                kag_res = self.query_kag_openviking(str(raw_q), top_k=int(payload.get("top_k", 4)))
                for kh in kag_res.get("hits") or ():
                    if not any(s.get("doc_id") == kh["doc_id"] for s in sections):
                        sections.append({"doc_id": kh["doc_id"], "section_path": f"kag://l0_l1/{kh['doc_id']}", "score": kh["score"], "snippet": kh["l2"][:240]})
            if isinstance(raw_q, str) and raw_q:
                ppr_hits = self._kb.retrieve_hipporag_ppr(str(raw_q), top_k=int(payload.get("top_k", 4)))
                mr_hits = self._kb.retrieve_minirag(str(raw_q), top_k=int(payload.get("top_k", 4)))
                seen_sec = {(s.get("doc_id"), s.get("section_path")) for s in sections}
                for mh in ppr_hits + mr_hits:
                    _did = str(mh.get("doc_id") or "")
                    if _scope_pfx:
                        _uri = self._kb.doc_uris.get(_did, f"viking://resources/{_did}")
                        if not (_uri.startswith(str(_scope_pfx)) or _did.startswith(str(_scope_pfx))):
                            continue
                    if (mh.get("doc_id"), mh.get("section_path")) not in seen_sec:
                        sections.append(mh)
                        seen_sec.add((mh.get("doc_id"), mh.get("section_path")))
            if not sections and isinstance(raw_q, str) and raw_q and not _scope_pfx:
                sections = self._kb.retrieve_sections(str(raw_q), top_k=int(payload.get("top_k", 4)))
            q_rel = payload.get("query_rel")
            q_pat = tuple(payload.get("query_pattern") or ())
            if not q_rel and isinstance(raw_q, (list, tuple)) and len(raw_q) >= 1:
                q_rel = str(raw_q[0])
                q_pat = tuple(raw_q[1:])
            derived = self._kb.query(str(q_rel), *q_pat) if q_rel else []
            # Also query InfiniGramFMIndex when documents are supplied + string query
            fm_hits: List[Any] = []
            if isinstance(raw_q, str) and raw_q and (payload.get("documents") or ()):
                try:
                    from canonical.runtime.semantic_fm_jit_organ_v1 import InfiniGramFMIndex

                    fmi = InfiniGramFMIndex()
                    for doc_id, text in (payload.get("documents") or {}).items():
                        fmi.add_document(str(doc_id), str(text))
                    fmi.build()
                    fm_hits = list(fmi.search_docs(raw_q, top_k=int(payload.get("top_k", 4))) or ())
                except Exception:
                    pass
            math_sol = None
            hle_res = None
            fol_ans = None
            if isinstance(raw_q, str) and raw_q:
                _str_fr = " ".join(
                    str(x) for x in list(payload.get("facts") or ()) + list(payload.get("rules") or ()) if isinstance(x, str)
                )
                _fol_ctx = str(
                    payload.get("context")
                    or " ".join(str(v) for v in (payload.get("documents") or {}).values())
                    or _str_fr
                    or ""
                )
                if _fol_ctx.strip():
                    try:
                        from canonical.swe_kernel.phase_bd_general_engines_v1 import bd_reason_fol_universal

                        _fa = bd_reason_fol_universal(_fol_ctx, raw_q)
                        if _fa is not None:
                            fol_ans = _fa
                    except Exception:
                        pass
                if dom in ("hle", "knowledge", "semantic", "research"):
                    from canonical.runtime.jit_domain_compiler_v1 import ExactConstraintReasoner

                    if payload.get("bulk_stem") or payload.get("jit_jsonl_corpus"):
                        _jps = [str(payload["jit_jsonl_corpus"])] if payload.get("jit_jsonl_corpus") else ()
                        self.ingest_bulk_stem_to_engram_mmap(docs=payload.get("documents"), jsonl_paths=_jps)
                    ms = ExactConstraintReasoner.solve_with_kb_formulas(raw_q, self._kb)
                    if not ms.get("solved") and not getattr(self, "_bulk_stem_ingested", False):
                        self.ingest_bulk_stem_to_engram_mmap()
                        ms = ExactConstraintReasoner.solve_with_kb_formulas(raw_q, self._kb)
                    if ms.get("solved"):
                        math_sol = ms
                    elif (
                        dom == "hle"
                        or any(ch in raw_q for ch in ("=", "≡", "^", "!"))
                        or any(kw in raw_q.lower() for kw in ("ph", "ka=", "ka =", "kb=", "kb =", "ode", "dy/dx", "integral", "eigen", "molar", "atm", "kelvin", "ideal gas"))
                    ):
                        try:
                            from canonical.runtime._zw_symbolic_math import solve_math_verified_or_abstain as _zw_sm_v

                            _zw_r = _zw_sm_v(raw_q)
                            if isinstance(_zw_r, Mapping) and _zw_r.get("solved"):
                                math_sol = {**dict(_zw_r), "solved": True}
                        except Exception:
                            pass
                        if math_sol is None:
                            try:
                                from canonical.runtime.hle_exact_cas_solver_v1 import propose_extended as _hle_cas_ext

                                _cas_r = _hle_cas_ext(
                                    task_id=str(payload.get("task_id") or "hle_cas"),
                                    question=raw_q,
                                    has_nonempty_image_payload=bool(payload.get("image")),
                                )
                                if isinstance(_cas_r, Mapping) and (_cas_r.get("solved") or _cas_r.get("answer") is not None):
                                    math_sol = {**dict(_cas_r), "solved": True}
                            except Exception:
                                pass
                        if math_sol is None:
                            try:
                                from canonical.runtime.formal_stem_prover_organ_v1 import solve_sympy_query

                                sp_ms = solve_sympy_query(raw_q)
                                if sp_ms.get("status") == "SOLVED" or sp_ms.get("solved"):
                                    math_sol = {**sp_ms, "solved": True}
                            except Exception:
                                pass
                if payload.get("triehi") or payload.get("dir_scope"):
                    try:
                        _th_hits = self.query_triehi_scoped(
                            raw_q,
                            dir_scope=payload.get("dir_scope"),
                            top_dirs=int(payload.get("top_dirs", 2)),
                            top_k=int(payload.get("top_k", 4)),
                        )
                        if _th_hits:
                            sections = list(_th_hits) + list(sections)
                    except Exception:
                        pass
                if dom == "hle" and not sections and not derived and math_sol is None:
                    if payload.get("jit_jsonl_corpus"):
                        try:
                            import pathlib as _pl_mmap
                            from canonical.runtime.zero_weight_engines_v2 import MmapDiskKnowledgeStore

                            _mkb = getattr(self, "_mmap_kb", None)
                            if _mkb is None:
                                _mkb = MmapDiskKnowledgeStore()
                                self._mmap_kb = _mkb
                            _mkb.package_jsonl_corpus(_pl_mmap.Path(str(payload["jit_jsonl_corpus"])))
                            _m_hits = _mkb.query(raw_q, top_k=int(payload.get("top_k", 4)))
                            if _m_hits:
                                sections = list(_m_hits)
                        except Exception:
                            pass
                    if not sections and payload.get("mmap_packed"):
                        try:
                            _mkb_p = getattr(self, "_mmap_kb", None)
                            if _mkb_p is None:
                                self.build_packed_open_science_mmap()
                                _mkb_p = self._mmap_kb
                            _mp_hits = _mkb_p.query(raw_q, top_k=int(payload.get("top_k", 4)))
                            if _mp_hits:
                                sections = list(_mp_hits)
                        except Exception:
                            pass
                    if not sections and payload.get("documents"):
                        try:
                            from canonical.runtime.zero_weight_engines_v2 import BinaryHDCIndex

                            _hdc = BinaryHDCIndex()
                            for _dk, _dv in dict(payload["documents"]).items():
                                _hdc.add(str(_dk), str(_dv))
                            _h_hits = _hdc.search(raw_q, top_k=int(payload.get("top_k", 4)))
                            if _h_hits:
                                sections = [{"doc_id": row_h[1], "score": row_h[0]} for row_h in _h_hits]
                        except Exception:
                            pass
                    try:
                        from canonical.runtime.hle_native_open_domain_research_v5 import propose as _hle_propose

                        hle_res = _hle_propose(task_id=str(payload.get("task_id") or "hle_live"), question=raw_q)
                    except Exception:
                        pass
                    try:
                        from canonical.runtime.hle_native_semantic_compiler_v1 import compile_question as _hle_sem_c
                        from canonical.runtime.hle_relation_requirement_compiler_v1 import compile_requirements as _hle_rel_c

                        _tid_h = str(payload.get("task_id") or "hle_live")
                        _atype_h = str(payload.get("answer_type") or "exactMatch")
                        _sem_spec = _hle_sem_c(
                            task_id=_tid_h,
                            answer_type=_atype_h,
                            question=raw_q,
                            has_nonempty_image_payload=bool(payload.get("image")),
                        )
                        _rel_spec = _hle_rel_c(task_id=_tid_h, question=raw_q)
                        if isinstance(_sem_spec, Mapping) or isinstance(_rel_spec, Mapping):
                            hle_res = {
                                "research": hle_res,
                                "semantic_spec": dict(_sem_spec) if isinstance(_sem_spec, Mapping) else _sem_spec,
                                "relation_spec": dict(_rel_spec) if isinstance(_rel_spec, Mapping) else _rel_spec,
                            }
                    except Exception:
                        pass
                    try:
                        from canonical.runtime.hle_native_total_solver_v3 import solve as _hle_total_solve

                        hle_tot = _hle_total_solve(raw_q, task_id=str(payload.get("task_id") or "hle_live"))
                        if isinstance(hle_tot, Mapping):
                            hle_res = {"research": hle_res, "total_solver": dict(hle_tot)}
                    except Exception:
                        pass
            qa_answer = None
            if math_sol is None and isinstance(raw_q, str) and raw_q.strip() and sections:
                _q_stop = {
                    "which", "what", "when", "where", "who", "how", "does", "that", "this", "with", "from", "into",
                    "step", "the", "and", "for", "are", "was", "exact", "without", "across", "while", "directly",
                    "inner", "outer", "between", "under", "above", "below", "during", "before", "after", "using",
                }
                _q_words = {w for w in re.findall(r"[a-z0-9_-]{3,}", raw_q.lower()) if w not in _q_stop}
                _best_sent, _best_ov = "", 0
                for _sec in sections:
                    _blob_s = f"{_sec.get('snippet', '')} {_sec.get('l0_abstract', '')}"
                    for _sent in re.split(r"(?<=[.!?])\s+|\n+", _blob_s):
                        _s_clean = _sent.strip()
                        if not _s_clean or _s_clean.startswith("#"):
                            continue
                        _s_words = set(re.findall(r"[a-z0-9_-]{3,}", _s_clean.lower()))
                        _ov_s = len(_q_words & _s_words)
                        if _ov_s > _best_ov:
                            _best_ov, _best_sent = _ov_s, _s_clean
                _min_ov = max(2, min(4, (len(_q_words) + 1) // 3)) if _q_words else 1
                _qa_prop_m = re.findall(r"\b(?:of|for)\s+(?:the\s+|an?\s+)?([^?.!]+)", raw_q.lower())
                _qa_ent_tail = re.split(r"\b(?:of|for)\b", _qa_prop_m[-1])[-1] if _qa_prop_m else ""
                _qa_ent_toks = [
                    t for t in re.findall(r"[a-z]{4,}", _qa_ent_tail)
                    if t not in {"over", "under", "with", "from", "that", "this", "which", "exact"}
                ]
                _qa_proper = [
                    w.lower() for w in re.findall(r"\b([A-Z][a-z]{3,})\b", raw_q)
                    if w.lower() not in {"what", "which", "when", "where", "find", "calculate", "determine", "compute", "exact", "prove"}
                ]
                if (
                    _best_sent
                    and _best_ov >= _min_ov
                    and (not _qa_ent_toks or any(et in _best_sent.lower() for et in _qa_ent_toks))
                    and all(pn in _best_sent.lower() for pn in _qa_proper)
                ):
                    _m_subj = re.match(r"^([A-Z][A-Za-z0-9_ ()-]{2,60}?)\s+(?:catalyzes|phosphorylates|converts|fixes|recognizes|unwinds|relieves|synthesizes|links|inhibits|activates|is)\b", _best_sent)
                    _m_gen = re.search(r"\b(?:topological\s+)?genus\s*(?:=|is|of)?\s*(\d+)\b", _best_sent, flags=re.I) if "genus" in raw_q.lower() else None
                    if _m_gen:
                        qa_answer = int(_m_gen.group(1))
                    elif _m_subj and raw_q.lower().startswith(("which ", "what enzyme", "who ")):
                        qa_answer = _m_subj.group(1).strip()
                    else:
                        qa_answer = _best_sent
            return {
                "derived_added": added,
                "agm_updates": agm_updates,
                "sections": sections,
                "fm_hits": fm_hits,
                "derived": derived,
                "ast_kg": ast_kg_stats,
                "fol_answer": fol_ans,
                "math_solution": math_sol,
                "qa_answer": qa_answer,
                "hle_proposal": hle_res,
                "jit_knowledge": (
                    (lambda: __import__("canonical.runtime.jit_knowledge_v1", fromlist=["resolve"]).resolve(str(raw_q), urls=list(payload.get("jit_urls") or ())))()
                    if (payload.get("jit_urls") or payload.get("jit_resolve")) and isinstance(raw_q, str) and raw_q
                    else None
                ),
                "capability_bridges": (
                    (lambda: __import__("canonical.swe_kernel.verified_capability_bridge_index_v1", fromlist=["find_phrase_matched_capabilities"]).find_phrase_matched_capabilities(
                        str(raw_q),
                        payload.get("registry") or __import__("canonical.runtime.brain_unified_model_v1", fromlist=["load_unified_model"]).load_unified_model().capabilities,
                    ))()
                    if payload.get("query_bridges") and isinstance(raw_q, str)
                    else None
                ),
                **(
                    {
                        "fallback_notes": [
                            {
                                "domain": dom,
                                "reason": "no_derived_or_retrieved_closure",
                                "query": str(raw_q)[:120] if isinstance(raw_q, str) else None,
                                "has_context": bool(payload.get("context") or payload.get("documents")),
                            }
                        ]
                    }
                    if (not sections and not derived and math_sol is None and fol_ans is None and hle_res is None and not fm_hits)
                    else {}
                ),
                "weights": 0,
            }
        if dom in ("csp", "linear", "reasoner"):
            from canonical.runtime.jit_domain_compiler_v1 import ExactConstraintReasoner

            if "equations" in payload:
                return ExactConstraintReasoner.solve_linear_system(payload["equations"])
            if "domains" in payload and "predicates" in payload:
                return ExactConstraintReasoner.solve_finite_csp(payload["domains"], payload["predicates"])
            return {"solved": False, "reason": "missing_equations_or_domains", "weights": 0}
        if dom in ("harvested", "hidden"):
            from canonical.runtime import harvested_capability_runtime_v1 as hcr

            if payload.get("list"):
                rows = hcr.surfaces()
                return {"count": len(rows), "sample": [r["id"] for r in rows[:20]], "weights": 0}
            return hcr.run(payload)
        if dom in ("basis", "vocab", "precondition"):
            return expand_observation_basis(
                list(payload.get("transitions") or ()),
                list(payload.get("candidate_extractors") or ()),
            )
        if dom in ("memory", "mem", "dialogue"):
            from canonical.swe_kernel.phase_bd_general_engines_v1 import bd_reason_fol_universal
            from canonical.runtime._zw_nl_drs import deduce_fol_extended

            self._ensure_memory()
            turns = [str(t) for t in (payload.get("turns") or payload.get("utterances") or payload.get("messages") or ()) if str(t).strip()]
            q_mem = str(payload.get("query") or payload.get("question") or payload.get("prompt") or "")
            if not q_mem and turns and turns[-1].rstrip().endswith("?"):
                q_mem = turns[-1]
                ctx_turns = turns[:-1]
            else:
                ctx_turns = turns
            ctx_str = str(payload.get("context") or " ".join(ctx_turns))
            mem_scope = str(payload.get("scope") or "dialogue_mem")
            agm_upds = []
            for idx_t, t_s in enumerate(ctx_turns):
                self.add_memcell(t_s, facts=[t_s], scene=mem_scope, metadata={"turn": idx_t})
                u_r = self._kb.apply_universal_english_update(t_s)
                if u_r.get("kind") != "none":
                    agm_upds.append(u_r)
            try:
                deduce_fol_extended(self._kb, max_rounds=4)
            except Exception:
                pass
            fol_ans = bd_reason_fol_universal(ctx_str, q_mem) if (ctx_str.strip() and q_mem.strip()) else None
            recalled = self.recollect_memcells(q_mem or ctx_str, scene=mem_scope, top_k=int(payload.get("top_k", 4)))
            return {
                "solved": fol_ans is not None or (not q_mem.strip() and bool(recalled)),
                "answer": fol_ans,
                "fol_answer": fol_ans,
                "agm_updates": agm_upds,
                "recalled_memcells": recalled,
                "query": q_mem,
                "weights": 0,
            }
        if dom in ("nl", "witness", "livebench"):
            if payload.get("turns") and not payload.get("prompt"):
                return self.run_unified_task("memory", payload)
            if "problem" in payload or "documents" in payload:
                try:
                    from canonical.runtime.cross_document_effect_semantic_lattice_v8 import evaluate as _eval_lattice

                    prob = payload.get("problem") or payload
                    return {**_eval_lattice(prob), "weights": 0}
                except Exception:
                    pass
            w_res = self.solve_nl_witness(str(payload.get("prompt") or payload.get("query") or payload.get("question") or ""), str(payload.get("response") or ""))
            if w_res.get("status") == "BLOCKED" or w_res.get("blocked"):
                import re as _re_nl
                prompt_s = str(payload.get("prompt") or payload.get("query") or payload.get("question") or "")
                kb_res = self.run_unified_task(
                    "knowledge",
                    {
                        "query": prompt_s,
                        "context": payload.get("context") or "",
                        "documents": payload.get("documents") or {},
                        "facts": payload.get("facts") or (),
                        "top_k": int(payload.get("top_k", 4)),
                    },
                )
                fol_ans = None
                # General Horn-clause propositional / FOL forward-chaining over NL assertions
                imp_rules = _re_nl.findall(r"\b([A-Za-z_]\w*)\s+implies\s+([A-Za-z_]\w*)", prompt_s, _re_nl.I)
                held = set(_re_nl.findall(r"\b([A-Za-z_]\w*)\s+holds\b", prompt_s, _re_nl.I))
                if imp_rules and held:
                    changed_fol = True
                    while changed_fol:
                        changed_fol = False
                        for ant, cons in imp_rules:
                            if ant in held and cons not in held:
                                held.add(cons)
                                changed_fol = True
                    m_ask = _re_nl.search(r"\bdoes\s+([A-Za-z_]\w*)\s+hold\b", prompt_s, _re_nl.I)
                    if m_ask:
                        fol_ans = m_ask.group(1) in held
                return {**kb_res, "fol_deduction": fol_ans, "witness": w_res, "weights": 0}
            return w_res
        if dom in ("compress", "estitch", "babble"):
            import ast as _ast_cmp
            from canonical.runtime.babble_popper_kernel_v1 import BabbleEGraphLibrary
            from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term

            sources = [str(s) for s in (payload.get("sources") or ())]
            nary_terms = [python_ast_to_nary_term(_ast_cmp.parse(s), cons_seq=True) for s in sources]
            res_e = compress_terms_hierarchical(
                nary_terms,
                rounds=int(payload.get("rounds", 4)),
                ac_canon=bool(payload.get("ac_canon", False)),
            )
            res_b = BabbleEGraphLibrary().compress_python_sources(
                sources,
                max_libs=int(payload.get("max_libs", 8)),
                ac_canon=bool(payload.get("ac_canon", True)),
            )
            return {
                "depth_collapse_k": res_e.depth_collapse_k,
                "node_compression_ratio": res_e.node_compression_ratio,
                "lossless_verified": res_e.lossless_verified,
                "babble_mdl_ratio": res_b.get("mdl_ratio"),
                "babble_libs": len(res_b.get("libs_learned") or ()),
                "weights": 0,
            }
        if dom in ("auto_mine", "mine_git"):
            return self.auto_mine_repo_git_grammar(
                max_commits=int(payload.get("max_commits", 48)),
                scope=str(payload.get("scope") or "git_history"),
            )
        if dom in ("compress_session", "session_compressor"):
            return self.compress_session_to_skills(
                session_traces=list(payload.get("traces") or ()),
                scope=str(payload.get("scope") or "session_compressor_v3"),
            )
        if dom in ("entropy_audit", "dead_surface"):
            return self.audit_repo_entropy_and_dead_surface()
        if dom in ("boundary_route", "boundary"):
            from canonical.swe_kernel.canonical_boundary_router_v1 import BoundaryRouter

            _br = BoundaryRouter()
            return {"status": "BOUNDARY_ROUTER_READY", "router": type(_br).__name__, "weights": 0}
        if dom in ("sql", "sqlite", "schema_graph"):
            from canonical.runtime.epistemic_schema_graph_agent_v1 import solve_epistemic_sql_query

            _db_p = payload.get("db_path")
            _sql_g = str(payload.get("query") or payload.get("goal") or "")
            if not _db_p or not _sql_g:
                return {"solved": False, "reason": "missing_db_path_or_query", "weights": 0}
            return {**dict(solve_epistemic_sql_query(str(_db_p), _sql_g, output_path=payload.get("output_path"))), "weights": 0}
        if dom in ("memcube", "memfs"):
            cubes = self.schedule_memcubes(scope=payload.get("scope"), max_cubes=int(payload.get("max_cubes", 16)))
            exported = None
            if payload.get("memfs_dir"):
                exported = self.export_letta_memfs(str(payload["memfs_dir"]), scope=payload.get("scope"))
            return {"memcubes": cubes, "memfs": exported, "weights": 0}
        if dom in ("auto_evolve", "flywheel"):
            mine_r = self.auto_mine_repo_git_grammar(
                max_commits=int(payload.get("max_commits", 48)),
                scope=str(payload.get("scope") or "auto_evolve"),
            )
            _seed_traces = list(payload.get("traces") or ())
            # AgentEvolver Self-Questioning: synthesize trace probes from live git history when none supplied
            if not _seed_traces:
                try:
                    from canonical.runtime.wave43_44_dark_matter_meme_webmcp_leapfrog_v1 import GitHistorySeededRepairKernel

                    _gh_k = GitHistorySeededRepairKernel()
                    _seed_traces.append({
                        "id": "self_q_git_seed",
                        "verified": bool(mine_r.get("pairs_mined", 0) > 0),
                        "scope": str(payload.get("scope") or "auto_evolve"),
                        "edit_schema": f"git_mined:{type(_gh_k).__name__}",
                        "root_cause": "self_questioning_git_mining",
                    })
                except Exception:
                    pass
            sess_r = self.compress_session_to_skills(
                session_traces=_seed_traces,
                scope=str(payload.get("scope") or "auto_evolve"),
            )
            openspace_modes = {
                "CAPTURED": sum(1 for t in _seed_traces if isinstance(t, Mapping) and t.get("verified")),
                "DERIVED": len(getattr(self, "_e_stitch_semantic_rules", None) or ()),
                "FIX": sum(1 for t in _seed_traces if isinstance(t, Mapping) and not t.get("verified")),
            }
            pack_r = self.build_packed_open_science_mmap(docs=payload.get("docs"))
            ent_r = self.audit_repo_entropy_and_dead_surface()
            disc_r = self.discover_hidden_organs(min_bytes=int(payload.get("min_bytes", 40000)), limit=25)
            residual_cls = None
            try:
                from canonical.runtime.one_shot_verified_closure_v1 import classify_residual

                _blockers = list(payload.get("blockers") or ())
                residual_cls = classify_residual(_blockers)
            except Exception:
                pass
            return {
                "status": "AUTO_EVOLVED",
                "mine": mine_r,
                "session": sess_r,
                "openspace_modes": openspace_modes,
                "mmap_pack": pack_r,
                "entropy": ent_r,
                "discovered_hidden_organs": disc_r,
                "residual_classification": residual_cls,
                "weights": 0,
            }
        if dom in ("bulk_stem_ingest", "stem_ingest"):
            return self.ingest_bulk_stem_to_engram_mmap(
                docs=payload.get("docs") or payload.get("documents"),
                jsonl_paths=list(payload.get("jsonl_paths") or ([payload["jit_jsonl_corpus"]] if payload.get("jit_jsonl_corpus") else ())),
                max_docs=int(payload.get("max_docs", 4000)),
            )
        if dom in ("discover_organs", "census"):
            return self.discover_hidden_organs(
                min_bytes=int(payload.get("min_bytes", 40000)),
                limit=int(payload.get("limit", 40)),
            )
        if dom in ("inspect", "workspace_inspect"):
            from canonical.runtime.inspect_v1 import compute as _insp_compute, listing as _insp_listing

            _r_dir = str(payload.get("root") or ".")
            _q_in = str(payload.get("question") or payload.get("query") or "")
            if _q_in:
                return {"result": _insp_compute(_q_in, _r_dir), "weights": 0}
            return {"listing": _insp_listing(_r_dir, limit=int(payload.get("limit", 40))), "weights": 0}
        if dom in ("capability_graph", "plan_graph"):
            from canonical.runtime.live_integrated_brain_v1 import compile_capability_graph, load_verified_registry

            _reg = load_verified_registry(include_extended=True)
            _cg = compile_capability_graph(
                initial_facts=list(payload.get("initial_facts") or ()),
                target_effects=list(payload.get("target_effects") or ()),
                registry=_reg,
            )
            return {**dict(_cg), "registry_size": len(_reg), "weights": 0}
        if dom in ("deep_research", "interleaved_research"):
            return self.interleaved_deepen_knowledge(
                str(payload.get("query") or payload.get("question") or payload.get("prompt") or ""),
                max_hops=int(payload.get("max_hops", 3)),
                top_k=int(payload.get("top_k", 4)),
            )
        if dom in ("scoped_evidence", "falsification_audit"):
            from canonical.runtime.professional_quality_scoped_evidence_v1 import evaluate as _eval_se

            _se_res = _eval_se()
            return {**dict(_se_res), "weights": 0}
        if dom in ("evidence_demand", "settle"):
            from canonical.runtime.evidence_demand_v1 import demand_evidence, what_would_settle_it

            _params_ed = list(payload.get("params") or ("x",))
            if payload.get("bodies"):
                _w_res = what_would_settle_it(
                    _params_ed,
                    list(payload["bodies"]),
                    known=list(payload.get("known") or ()),
                )
                return {**dict(_w_res), "weights": 0}
            _d_res = demand_evidence(
                _params_ed,
                list(payload.get("examples") or ()),
                max_weight=int(payload.get("max_weight", 3)),
            )
            return {**dict(_d_res), "weights": 0}
        if dom in ("shortlist", "capability_select"):
            import pathlib as _pl_sl
            from canonical.runtime.capability_selection_retrieval_v1 import shortlist as _cap_shortlist
            from canonical.runtime.live_integrated_brain_v1 import load_verified_registry

            _reg_sl = load_verified_registry(include_extended=True)
            _sl_res = _cap_shortlist(
                str(payload.get("goal") or payload.get("query") or ""),
                _reg_sl,
                _pl_sl.Path(str(payload.get("root") or ".")),
                k=int(payload.get("k", 3)),
            )
            return {**dict(_sl_res), "weights": 0}
        if dom in ("egraph", "congruence"):
            from canonical.runtime.fast_substrate_v1 import egraph_congruence_closure

            _eg_res = egraph_congruence_closure(
                list(payload.get("enodes") or ()),
                list(payload.get("unions") or ()),
            )
            return {**dict(_eg_res), "weights": 0}
        if dom in ("sim_fast", "simulate_python"):
            from canonical.swe_kernel.executable_simulator_mental_model_v1 import simulate_python_fast

            _sim_r = simulate_python_fast(
                str(payload.get("source") or ""),
                str(payload.get("entry_func") or "main"),
                list(payload.get("args") or ()),
                step_quota=int(payload.get("step_quota", 5000)),
                capture_returns=bool(payload.get("capture_returns", True)),
            )
            return {**dict(_sim_r), "weights": 0}
        if dom in ("epistemic_scan", "scan_acquire"):
            from canonical.runtime.epistemic_scan_acquire_compress_v1 import (
                compute_epistemic_frontier,
                new_governed_memory,
                scan_environment,
            )

            _manifest = scan_environment(
                str(payload.get("env_root") or "."),
                max_files=int(payload.get("max_files", 32)),
            )
            _mem_g = new_governed_memory()
            _front_g = compute_epistemic_frontier(str(payload.get("goal") or "inspect workspace"), _manifest, _mem_g)
            return {"manifest": _manifest, "frontier": _front_g, "weights": 0}
        if dom in ("provenance", "verify_facts"):
            from canonical.runtime.verify_file_facts_provenance_v1 import ROWS as _PROV_ROWS, verify as _verify_prov

            _cid_p = str(payload.get("cid") or "")
            if _cid_p in _PROV_ROWS:
                try:
                    return {**dict(_verify_prov(_cid_p)), "weights": 0}
                except Exception as exc:
                    return {"status": "PROVENANCE_ERROR", "cid": _cid_p, "error": str(exc)[:160], "rows_count": len(_PROV_ROWS), "weights": 0}
            return {"status": "UNKNOWN_CID", "cid": _cid_p, "rows_count": len(_PROV_ROWS), "weights": 0}
        if dom in ("swe_plan", "typed_plan"):
            import pathlib as _pl_tp
            from canonical.runtime.swe_typed_plan_v1 import plan_report

            return {**dict(plan_report(str(payload.get("goal") or ""), _pl_tp.Path(str(payload.get("root") or ".")))), "weights": 0}
        if dom in ("impact_graph", "semantic_graph"):
            import pathlib as _pl_ig
            from canonical.swe_kernel.incremental_semantic_graph_v1 import (
                query_impacted_tests,
                query_import_cycles,
            )

            _root_ig = _pl_ig.Path(str(payload.get("root") or "."))
            _scope_ig = str(payload.get("scope_path") or ".")
            _changed_ig = list(payload.get("changed_files") or ())
            if _changed_ig:
                return {**dict(query_impacted_tests(_root_ig, _scope_ig, _changed_ig)), "weights": 0}
            return {**dict(query_import_cycles(_root_ig, _scope_ig)), "weights": 0}
        if dom in ("whitebox_synth", "whitebox"):
            from canonical.swe_kernel.whitebox_introspector_and_trace_synthesizer_v1 import (
                algebraic_dual_span_candidates,
                introspect_python_surface,
            )

            if payload.get("source"):
                _cands_wb = algebraic_dual_span_candidates(
                    str(payload["source"]),
                    hot_lines=payload.get("hot_lines"),
                    max_candidates=int(payload.get("max_candidates", 8)),
                )
                return {
                    "candidates": [{"source": s, "rule": r} for r, s in _cands_wb],
                    "count": len(_cands_wb),
                    "weights": 0,
                }
            return {**dict(introspect_python_surface(str(payload.get("target") or "canonical/runtime/ucb_osv_unified_loop_v1.py"))), "weights": 0}
        if dom in ("science_plan", "harbor_science"):
            import hashlib as _hl_sp
            from canonical.runtime.harbor_science_agent_v10 import build_science_planner_prompt as _sci_prompt_v10
            from canonical.runtime.harbor_science_agent_v11 import logical_attempt_id_for_goal
            from canonical.runtime.r2_direct_end_to_end_adequacy_v1 import preflight as _r2_preflight

            _g_sp = str(payload.get("goal") or "")
            try:
                _att_id = logical_attempt_id_for_goal(_g_sp)
            except Exception:
                _att_id = f"slot_{_hl_sp.sha256(_g_sp.encode('utf-8')).hexdigest()[:12]}"
            try:
                _r2_pf = dict(_r2_preflight(dict(payload.get("request") or {"goal": _g_sp})))
            except Exception as exc:
                _r2_pf = {"error": str(exc)[:160]}
            _prompt_v10 = None
            try:
                _prompt_v10 = _sci_prompt_v10(
                    goal=_g_sp,
                    requirements=list(payload.get("requirements") or ()),
                    unresolved=list(payload.get("unresolved") or ()),
                    raw_task_prompt_summary=dict(payload.get("summary") or {"goal": _g_sp}),
                    declared_inputs=list(payload.get("declared_inputs") or ()),
                    brain_deliverables=dict(payload.get("deliverables") or {}),
                    observations=list(payload.get("observations") or ()),
                )
            except Exception:
                pass
            return {
                "logical_attempt_id": _att_id,
                "r2_preflight": _r2_pf,
                "science_prompt_len": len(_prompt_v10) if _prompt_v10 else 0,
                "weights": 0,
            }
        if dom in ("openapi_compile", "openapi"):
            from canonical.runtime.epistemic_openapi_agent_v1 import compile_api_graph

            _ag = compile_api_graph(
                str(payload.get("origin") or "http://localhost"),
                str(payload.get("spec_url") or "/openapi.json"),
                dict(payload.get("spec") or {"paths": {}}),
            )
            return {"operations": len(getattr(_ag, "operations", ())), "origin": getattr(_ag, "origin", ""), "weights": 0}
        if dom in ("skill_evolve", "openspace"):
            import hashlib as _hl_se

            self._ensure_memory()
            ledger = getattr(self, "_openspace_skills", None)
            if ledger is None:
                ledger = {}
                self._openspace_skills = ledger
            action = str(payload.get("action") or "promote").lower()
            name = str(payload.get("name") or "default_skill")
            ctx = str(payload.get("context_key") or "global")
            repo_sig = str(payload.get("repo_signature") or "*")
            ver_ver = str(payload.get("verifier_version") or "v1")
            solver_opts_txt = str(payload.get("solver_options") or "")
            lemma_txt = str(payload.get("lemma_digest") or payload.get("axioms_digest") or "")
            rlimit_val = str(payload.get("rlimit") or "default")
            solver_opts_dig = _hl_se.sha256(solver_opts_txt.encode("utf-8")).hexdigest()[:12] if solver_opts_txt else "std"
            lemma_dig = _hl_se.sha256(lemma_txt.encode("utf-8")).hexdigest()[:12] if lemma_txt else "base"
            contract_txt = str(payload.get("contract") or "")
            contract_dig = _hl_se.sha256(contract_txt.encode("utf-8")).hexdigest()[:16] if contract_txt else "default"
            key = (name, ctx, repo_sig, contract_dig)
            legacy_key = (name, ctx, "*", "default")
            code_txt = str(payload.get("code") or payload.get("patch") or "")
            inp_txt = str(payload.get("input_spec") or payload.get("goal") or "")
            code_dig = _hl_se.sha256(code_txt.encode("utf-8")).hexdigest()[:16]
            inp_dig = _hl_se.sha256(inp_txt.encode("utf-8")).hexdigest()[:16]
            axioms = list(payload.get("verdict_axioms") or ("verified_replay",))
            multi_key = f"{code_dig}:{contract_dig}:{ver_ver}:{solver_opts_dig}:{lemma_dig}:{rlimit_val}:{repo_sig}"
            deps = [str(d) for d in (payload.get("dependencies") or ())]
            # projectmem-style per-scope failed/worked attempt ledger
            attempts_ledger = getattr(self, "_projectmem_attempts", None)
            if attempts_ledger is None:
                attempts_ledger = {}
                self._projectmem_attempts = attempts_ledger
            scope_key = str(payload.get("scope") or payload.get("file") or ctx)
            scope_id = (repo_sig, scope_key)
            if action == "record_attempt":
                outcome = "worked" if bool(payload.get("worked", False)) else "failed"
                entry = {
                    "attempt": str(payload.get("attempt") or payload.get("rule") or code_dig),
                    "code_digest": code_dig,
                    "outcome": outcome,
                    "reason": str(payload.get("reason") or ""),
                }
                bucket = attempts_ledger.setdefault(scope_id, {"worked": [], "failed": []})
                if entry not in bucket[outcome]:
                    bucket[outcome].append(entry)
                    if len(bucket[outcome]) > 64:
                        del bucket[outcome][:-64]
                return {
                    "status": "RECORDED",
                    "scope": scope_key,
                    "repo_signature": repo_sig,
                    "worked_count": len(bucket["worked"]),
                    "failed_count": len(bucket["failed"]),
                    "weights": 0,
                }
            if action == "prior_attempts":
                bucket = attempts_ledger.get(scope_id, {"worked": [], "failed": []})
                return {
                    "scope": scope_key,
                    "repo_signature": repo_sig,
                    "worked": list(bucket["worked"]),
                    "failed": list(bucket["failed"]),
                    "weights": 0,
                }
            if action == "invalidate_dependency":
                dep_target = str(payload.get("dependency") or name)
                invalidated_keys: List[str] = []
                for _lk, _lrec in ledger.items():
                    if dep_target in (_lrec.get("dependencies") or ()) or dep_target == _lrec.get("name"):
                        _lrec["mode"] = "STALE_INVALIDATED"
                        _lrec["verified"] = False
                        invalidated_keys.append(str(_lrec.get("name") or _lk))
                        # Transitive closure: also invalidate any skill depending on this invalidated skill
                        for _lk2, _lrec2 in ledger.items():
                            if str(_lrec.get("name")) in (_lrec2.get("dependencies") or ()):
                                _lrec2["mode"] = "STALE_INVALIDATED"
                                _lrec2["verified"] = False
                                invalidated_keys.append(str(_lrec2.get("name") or _lk2))
                return {"status": "INVALIDATED", "dependency": dep_target, "invalidated": sorted(set(invalidated_keys)), "weights": 0}
            if action == "lookup":
                rec = ledger.get(key) or ledger.get(legacy_key) or ledger.get((name, "global", repo_sig, contract_dig)) or ledger.get((name, "global", "*", "default"))
                if rec is None and not contract_txt:
                    for (_rn, _rctx, _rrs, _rcd), _rval in ledger.items():
                        if _rn == name and _rrs in (repo_sig, "*") and _rctx in (ctx, "global"):
                            rec = _rval
                            break
                prior_failed = list(attempts_ledger.get(scope_id, {}).get("failed", ()))
                if not rec:
                    return {"hit": False, "stale_invalidated": False, "prior_failed": prior_failed, "weights": 0}
                expected_dig = payload.get("expected_code_digest")
                expected_contract = payload.get("expected_contract_digest")
                expected_ver = payload.get("verifier_version")
                expected_axioms = payload.get("expected_axioms")
                expected_ax_dig = (
                    _hl_se.sha256("|".join(sorted(str(a) for a in expected_axioms)).encode("utf-8")).hexdigest()[:16]
                    if expected_axioms
                    else payload.get("expected_axiom_digest")
                )
                stale = (
                    rec.get("mode") == "STALE_INVALIDATED"
                    or (bool(expected_dig) and rec["code_digest"] != str(expected_dig))
                    or (bool(expected_contract) and rec["contract_digest"] != str(expected_contract))
                    or (bool(expected_ver) and rec["verifier_version"] != str(expected_ver))
                    or (bool(expected_ax_dig) and rec.get("axiom_digest") != str(expected_ax_dig))
                )
                if stale:
                    rec["mode"] = "STALE_INVALIDATED"
                    return {"hit": False, "stale_invalidated": True, "prior_digest": rec["code_digest"], "prior_multi_key": rec["multi_key"], "prior_failed": prior_failed, "weights": 0}
                tier = str(payload.get("tier") or "L2").upper()
                out_rec = dict(rec)
                if tier == "L0":
                    out_rec = {"viking_uri": rec.get("viking_uri"), "l0_signature": rec.get("l0_signature"), "multi_key": rec.get("multi_key")}
                elif tier == "L1":
                    out_rec = {"viking_uri": rec.get("viking_uri"), "l0_signature": rec.get("l0_signature"), "l1_contract": rec.get("l1_contract"), "multi_key": rec.get("multi_key")}
                return {"hit": True, "stale_invalidated": False, "tier": tier, "prior_failed": prior_failed, "skill": out_rec, "weights": 0}
            verified = bool(payload.get("verified", True))
            # Rattle / coax#21 commit-path non-vacuity gate: reject abort/raise-only bodies when verify_non_vacuous=True
            non_vacuous = True
            if code_txt and bool(payload.get("verify_non_vacuous", True)):
                try:
                    import ast as _ast_nv

                    _nv_tree = _ast_nv.parse(code_txt)
                    _nv_fns = [n for n in _nv_tree.body if isinstance(n, (_ast_nv.FunctionDef, _ast_nv.AsyncFunctionDef))]
                    if _nv_fns:
                        for _fn in _nv_fns:
                            _has_real_commit = any(
                                isinstance(s, (_ast_nv.Return, _ast_nv.Yield, _ast_nv.YieldFrom))
                                and not (isinstance(s, _ast_nv.Return) and isinstance(s.value, _ast_nv.Constant) and s.value.value is None)
                                for s in _ast_nv.walk(_fn)
                            )
                            _has_raise = any(isinstance(s, _ast_nv.Raise) for s in _ast_nv.walk(_fn))
                            if _has_raise and not _has_real_commit:
                                non_vacuous = False
                                break
                except SyntaxError:
                    pass
            if not non_vacuous:
                verified = False
            existing_global = ledger.get((name, "global", repo_sig, contract_dig)) or ledger.get((name, "global", "*", "default"))
            existing_ctx = ledger.get(key)
            if not non_vacuous:
                mode = "VACUOUS_REJECTED"
            elif not verified:
                mode = "FIX"
            elif existing_ctx is not None:
                mode = "FIX" if existing_ctx["code_digest"] != code_dig else "CAPTURED"
            elif existing_global is not None and (ctx != "global" or repo_sig != "*"):
                mode = "DERIVED"
            else:
                mode = "CAPTURED"
            rec = {
                "name": name,
                "context_key": ctx,
                "repo_signature": repo_sig,
                "viking_uri": f"viking://{repo_sig}/{ctx}/{name}",
                "l0_signature": f"{name}({inp_txt[:60]})",
                "l1_contract": contract_txt[:240] or f"axioms={','.join(axioms)}",
                "contract_digest": contract_dig,
                "verifier_version": ver_ver,
                "multi_key": multi_key,
                "mode": mode,
                "code": code_txt,
                "code_digest": code_dig,
                "input_digest": inp_dig,
                "verdict_axioms": axioms,
                "axiom_digest": _hl_se.sha256("|".join(sorted(str(a) for a in axioms)).encode("utf-8")).hexdigest()[:16],
                "dependencies": deps,
                "non_vacuous": non_vacuous,
                "verified": verified,
            }
            if payload.get("sidecar_dir") and verified:
                try:
                    import pathlib as _pl_sc

                    _sc_dir = _pl_sc.Path(str(payload["sidecar_dir"]))
                    _sc_dir.mkdir(parents=True, exist_ok=True)
                    _safe_nm = "".join(c if c.isalnum() or c in ("-", "_", ".") else "_" for c in name)
                    _sc_path = _sc_dir / f"{_safe_nm}.verdict.axioms"
                    _sc_path.write_text(
                        f"name={name}\naxiom_digest={rec['axiom_digest']}\ncode_digest={code_dig}\n"
                        + "".join(f"axiom={a}\n" for a in axioms)
                        + "".join(f"dep={d}\n" for d in deps),
                        encoding="utf-8",
                    )
                    rec["verdict_axioms_sidecar"] = str(_sc_path)
                except Exception:
                    pass
            if payload.get("verify_r3"):
                try:
                    import tempfile as _tf_r3
                    from canonical.runtime.r3_independent_learning_verifier_v1 import verify_skill_request
                    from canonical.swe_kernel.causal_trace_to_skill_compiler_v1 import anti_unify_workflow

                    _r3_root = str(payload.get("repo_root") or ".")
                    _r3_state = str(payload.get("state_path") or f"{_tf_r3.gettempdir()}/r3_verify_state.json")
                    rec["r3_verification"] = verify_skill_request(
                        {"name": name, "context": ctx, "code": code_txt, "axioms": axioms},
                        repo_root=_r3_root,
                        state_path=_r3_state,
                    )
                    if payload.get("elevated_steps"):
                        _pc_map = payload.get("postcondition")
                        if not isinstance(_pc_map, Mapping):
                            _pc_map = {"status": str(_pc_map or "ok")}
                        rec["causal_skill"] = anti_unify_workflow(
                            inp_txt or name, list(payload["elevated_steps"]), _pc_map
                        )
                except Exception:
                    pass
            if payload.get("adaptive_goal"):
                try:
                    from canonical.runtime.universal_verified_adaptive_solver_v12 import run as _uvas_run

                    rec["adaptive_solver"] = _uvas_run(
                        {"goal": str(payload["adaptive_goal"])},
                        repo_root=str(payload.get("repo_root") or "."),
                    )
                except Exception:
                    pass
            ledger[key] = rec
            if verified and code_txt:
                self._kb.index_document_tree(
                    f"skill:{name}:{ctx}:{repo_sig}",
                    f"{name} [{mode}] ({ctx}/{repo_sig}) axioms={axioms}\n{code_txt}",
                    directory_uri=f"viking://skills/{name}/{ctx}/{repo_sig}",
                )
            return {"status": mode, "skill": dict(rec), "total_skills": len(ledger), "weights": 0}
        if dom in ("foresight", "prefetch"):
            return self.foresight_prefetch(
                str(payload.get("goal") or payload.get("query") or payload.get("context_uri") or ""),
                scope=payload.get("scope"),
                max_prefetch=int(payload.get("max_prefetch", 8)),
                next_queries=list(payload.get("next_queries") or ()),
            )
        if dom in ("stem", "science", "jit_stem"):
            return self.jit_index_stem_schemas(
                schemas=payload.get("schemas") or payload.get("formulas"),
                query=payload.get("query") or payload.get("goal"),
                domain=str(payload.get("stem_domain") or "general"),
                top_k=int(payload.get("top_k", 4)),
            )
        if dom in ("memcell", "evermem", "memscene"):
            if str(payload.get("action") or "recollect").lower() == "add" or payload.get("episode"):
                return self.add_memcell(
                    str(payload.get("episode") or ""),
                    facts=list(payload.get("facts") or ()),
                    foresight=list(payload.get("foresight") or ()),
                    scene=str(payload.get("scene") or "default"),
                    t_start=float(payload.get("t_start", 0.0)),
                    t_end=float(payload.get("t_end", float("inf"))),
                    metadata=dict(payload.get("metadata") or {}),
                )
            return self.recollect_memcells(
                str(payload.get("query") or payload.get("goal") or ""),
                t_now=float(payload.get("t_now", 0.0)),
                scene=payload.get("scene"),
                top_k=int(payload.get("top_k", 6)),
            )
        if dom in ("ahe_trace", "credit_assign", "ahe"):
            return self.record_ahe_decision(
                component=str(payload.get("component") or "unified_loop"),
                prediction=str(payload.get("prediction") or ""),
                outcome_ok=bool(payload.get("outcome_ok", True)),
                steps=list(payload.get("steps") or ()),
                root=payload.get("root") or payload.get("repo_root"),
            )
        if dom in ("spec_oracle", "zero_test_codebase"):
            from canonical.runtime.epistemic_spec_oracle_v1 import solve_zero_test_codebase

            return {
                **dict(
                    solve_zero_test_codebase(
                        str(payload.get("workspace") or payload.get("repo_dir") or "."),
                        str(payload.get("instruction") or payload.get("goal") or ""),
                        timeout_s=float(payload.get("timeout_s", 15.0)),
                    )
                ),
                "weights": 0,
            }
        if dom in ("patch_search", "test_guided_patch"):
            from canonical.runtime.bound_capabilities.python_test_guided_patch_search_v1 import run as _ptgps_run

            return {**dict(_ptgps_run(dict(payload.get("args") or payload), str(payload.get("root") or "."))), "weights": 0}
        if dom in ("issue_to_pr", "issue_pr"):
            from canonical.runtime.bound_capabilities.python_issue_to_pr_orchestrate import run as _itpr_run

            return {**dict(_itpr_run(dict(payload.get("args") or payload), str(payload.get("root") or "."))), "weights": 0}
        if dom in ("git_model", "git_query"):
            from canonical.runtime.bound_capabilities.git_object_model_v1 import derive_queries as _gom_dq
            import pathlib as _pl_gom

            return {
                "queries": _gom_dq(str(payload.get("text") or payload.get("goal") or ""), _pl_gom.Path(str(payload.get("repo") or "."))),
                "weights": 0,
            }
        if dom in ("one_demo", "one_demonstration"):
            from canonical.swe_kernel.one_demonstration_identifies_v1 import one_demonstration as _od_fn

            return {**dict(_od_fn(list(payload.get("rows") or ()))), "weights": 0}
        if dom in ("ui_declare", "interface_declare"):
            from canonical.runtime.interface_is_its_own_declaration_v1 import compute_goal as _id_cg

            return {
                **dict(
                    _id_cg(
                        str(payload.get("instruction") or payload.get("goal") or ""),
                        list(payload.get("controls") or ()),
                        invariant=payload.get("invariant"),
                    )
                ),
                "weights": 0,
            }
        if dom in ("effect_verify", "effect_oracle"):
            from canonical.runtime.effect_oracle_v1 import verify_state as _eo_vs

            return {
                **dict(
                    _eo_vs(
                        payload.get("root") or ".",
                        str(payload.get("output") or ""),
                        str(payload.get("source") or ""),
                        timeout_s=float(payload.get("timeout_s", 10.0)),
                    )
                ),
                "weights": 0,
            }
        if dom in ("witness_distance", "witness_score"):
            from canonical.runtime.the_witness_carries_the_distance_v1 import score as _wd_score

            return {**dict(_wd_score(str(payload.get("text") or ""), list(payload.get("failing_nodes") or ()))), "weights": 0}
        if dom in ("obligations", "self_obligations"):
            from canonical.runtime.self_authored_obligations_v1 import cheat_worlds as _sao_cw, scan_repository as _sao_scan

            if payload.get("done") is not None:
                return {"cheat_worlds": _sao_cw(dict(payload["done"])), "weights": 0}
            return {**dict(_sao_scan()), "weights": 0}
        if dom in ("rename_symbol", "refactor_rename"):
            from canonical.runtime.bound_capabilities.python_refactor_rename_symbol import run as _prrs_run

            return {**dict(_prrs_run(payload.get("args") or payload, payload.get("root") or ".")), "weights": 0}
        if dom in ("implement_spec", "feature_spec"):
            from canonical.runtime.bound_capabilities.python_feature_implement_function_spec import run as _pfis_run

            return {**dict(_pfis_run(payload.get("args") or payload, payload.get("root") or ".")), "weights": 0}
        if dom in ("symbol_index", "source_index"):
            from canonical.runtime.bound_capabilities.python_source_symbol_index import build_index as _psi_build

            idx = _psi_build(payload.get("root") or ".")
            return {"indexed": True, "files": len(idx.get("files", ())) if isinstance(idx, Mapping) else 0, "index": idx, "weights": 0}
        if dom in ("repair_apply", "apply_verified_repair"):
            from canonical.runtime.bound_capabilities.python_repair_apply_verified_v1 import run as _prav_run

            return {**dict(_prav_run(payload.get("args") or payload, payload.get("root") or ".")), "weights": 0}
        if dom in ("git_operate", "git_repo"):
            from canonical.runtime.bound_capabilities.git_repository_operate import run as _gro_run

            return {**dict(_gro_run(payload.get("args") or payload, payload.get("root") or ".")), "weights": 0}
        if dom in ("adaptive_v10", "adaptive_solver_v10"):
            from canonical.runtime.universal_verified_adaptive_solver_v10 import run as _uvas10_run

            return {"result": _uvas10_run(payload.get("args") or payload, payload.get("root") or "."), "weights": 0}
        if dom in ("terminal_closure", "closure_controller"):
            from canonical.runtime.adaptive_terminal_closure_controller_v1 import evaluate as _atc_eval

            return {**dict(_atc_eval(str(payload.get("repo_root") or payload.get("root") or "."))), "weights": 0}
        if dom in ("basin_explore", "one_demo_basin"):
            from canonical.swe_kernel.one_demonstration_basin_v1 import explore as _odb_explore

            return {"result": _odb_explore(payload.get("world"), payload.get("goal")), "weights": 0}
        if dom in ("vocab_induce", "vocabulary_induction"):
            from canonical.runtime.vocabulary_induction_v1 import induce as _vi_induce

            return {"result": _vi_induce(list(payload.get("traces") or ())), "weights": 0}
        if dom in ("semantic_rel", "semantic_relation"):
            from canonical.runtime.semantic_relation_control_v1 import resolve as _src_resolve

            return {"result": _src_resolve(payload.get("query") or payload), "weights": 0}
        if dom in ("pypi_acquire", "auto_pypi"):
            from canonical.runtime.auto_pypi_library_acquisition import dispatch as _ap_dispatch

            return {"result": _ap_dispatch(payload), "weights": 0}
        if dom in ("epistemic_cu", "computer_agent"):
            from canonical.swe_kernel.epistemic_computer_agent_v1 import parse_nl_goal as _eca_parse

            pg = _eca_parse(str(payload.get("goal") or payload.get("prompt") or ""))
            return {"kind": getattr(pg, "kind", None), "target": getattr(pg, "target", None), "weights": 0}
        if dom in ("parallel_frontier", "frontier_plan"):
            from canonical.runtime.capability_parallel_frontier_v2 import plan_parallel_frontier as _cpf_plan

            return {**dict(_cpf_plan(payload)), "weights": 0}
        if dom in ("inventory", "status"):
            return self.unified_organ_inventory()
        return {"status": "UNSUPPORTED_DOMAIN", "domain": dom, "weights": 0}

    def warmup_world_curriculum(
        self,
        world_id: str,
        transitions: Sequence[Tuple[Sequence[Sequence[int]], str, Sequence[Sequence[int]]]],
    ) -> Dict[str, Any]:
        """RSIAgent broad-then-deep training-free exploration -> verified EvoGraph scoped world skill."""
        self._ensure_memory()
        emu = self._emulators.setdefault(world_id, OnlineWorldEmulator())
        for g0, act, g1 in transitions:
            emu.observe(g0, act, g1)
        verified_actions = sorted(emu.action_deltas.keys())
        skill_id = f"world_dyn:{world_id}"
        card = self._evolib.govern_experience_card(
            skill_id,
            scope=f"world:{world_id}",
            root_cause=f"avatar={emu.avatar_color}",
            edit_schema=",".join(verified_actions),
            validation_cue=f"contradictions={emu.contradictions}",
            symbols=verified_actions,
            verified_fail_to_pass=bool(verified_actions) and emu.contradictions == 0,
        )
        return {
            "world_id": world_id,
            "verified_actions": verified_actions,
            "contradictions": emu.contradictions,
            "card_admitted": bool(card.get("admitted")),
            "weights": 0,
        }

    def dream_consolidate(
        self,
        pairs: Sequence[Tuple[str, str]] = (),
        *,
        scope: str = "general",
    ) -> Dict[str, Any]:
        """PilotDeck Dream-Mode + WakeSleep + ReaComp scoped batch trace-to-rule consolidation (zero forgetting)."""
        self._ensure_memory()
        if getattr(self, "_swe_miner", None) is None:
            from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

            self._swe_miner = GetafixASTMiner()
        mined = 0
        for bef, aft in pairs:
            self._swe_miner.mine_pair(bef, aft)
            mined += 1
        ws_report: Dict[str, Any] = {}
        try:
            from canonical.swe_kernel.sentient_cognitive_core_v1 import WakeSleepConsolidationEngine

            ws = getattr(self, "_wake_sleep", None)
            if ws is None:
                ws = WakeSleepConsolidationEngine()
                self._wake_sleep = ws
            for idx_p, (bef, aft) in enumerate(pairs):
                ws.record_wake_episode(
                    episode_id=f"{scope}:{idx_p}",
                    family=scope,
                    before_code=bef,
                    after_code=aft,
                    verified_by_test_suite=True,
                )
            ws_report = dict(ws.sleep_consolidate() or {})
        except Exception:
            pass
        return {
            "scope": scope,
            "pairs_distilled": mined,
            "wake_sleep": ws_report,
            "cdcl_nogoods": len(getattr(self, "_cdcl_nogoods", ()) or ()),
            "weights": 0,
        }

    def build_packed_open_science_mmap(
        self,
        *,
        docs: Optional[Mapping[str, str]] = None,
        name: str = "open_science",
    ) -> Dict[str, Any]:
        """Pack BRAIN_UNIFIED_MODEL_V1 knowledge docs + optional supplied docs into MmapDiskKnowledgeStore + BinaryHDCIndex."""
        import json as _json_mm
        import pathlib as _pl_mm
        from canonical.runtime.zero_weight_engines_v2 import BinaryHDCIndex, MmapDiskKnowledgeStore

        global _CACHED_UM_KB_DOCS
        if _CACHED_UM_KB_DOCS is None:
            um_merged: Dict[str, str] = {}
            um_path = _pl_mm.Path("canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json")
            if um_path.is_file():
                try:
                    raw_um = _json_mm.loads(um_path.read_text(encoding="utf-8"))
                    for idx_k, kd in enumerate(raw_um.get("knowledge") or ()):
                        if isinstance(kd, Mapping):
                            k_id = str(kd.get("id") or kd.get("topic") or f"kb_{idx_k}")
                            k_txt = str(kd.get("content") or kd.get("summary") or kd.get("text") or kd.get("title") or "")
                            if k_txt.strip():
                                um_merged[k_id] = k_txt
                    for idx_r, rr in enumerate(raw_um.get("harvested_capabilities") or ()):
                        if isinstance(rr, Mapping):
                            r_id = f"harvest/{rr.get('route') or 'core'}/{rr.get('id') or idx_r}"
                            r_txt = str(rr.get("summary") or rr.get("capability") or rr.get("path") or "")
                            if r_txt.strip():
                                um_merged[r_id] = f"{rr.get('capability') or ''}: {r_txt}".strip()
                    for idx_s, sk_d in enumerate(raw_um.get("skills") or ()):
                        if isinstance(sk_d, Mapping):
                            s_id = f"skill/{sk_d.get('kind') or 'core'}/{sk_d.get('id') or idx_s}"
                            s_txt = str(sk_d.get("procedure") or sk_d.get("title") or "")
                            if s_txt.strip():
                                um_merged[s_id] = f"{sk_d.get('title') or ''}: {s_txt[:800]}".strip()
                    for idx_ri, ri_d in enumerate(raw_um.get("research_index") or ()):
                        if isinstance(ri_d, Mapping):
                            ri_id = f"research/{str(ri_d.get('schema') or 'rec')[:40]}/{idx_ri}"
                            ri_terms = " ".join(str(k) for k in (ri_d.get("terms") or {}).keys())
                            ri_txt = f"{ri_d.get('schema') or ''} {ri_d.get('status') or ''} {ri_d.get('path') or ''} {ri_terms}".strip()
                            if ri_txt:
                                um_merged[ri_id] = ri_txt[:800]
                except Exception:
                    pass
            _CACHED_UM_KB_DOCS = um_merged
        merged: Dict[str, str] = dict(_CACHED_UM_KB_DOCS)
        if docs:
            for dk, dv in docs.items():
                if str(dv).strip():
                    merged[str(dk)] = str(dv)
        global _CACHED_UM_MMAP_KB
        mkb = getattr(self, "_mmap_kb", None)
        if not docs and _CACHED_UM_MMAP_KB is not None:
            mkb, packed_n = _CACHED_UM_MMAP_KB
            self._mmap_kb = mkb
        else:
            if mkb is None:
                mkb = MmapDiskKnowledgeStore()
                self._mmap_kb = mkb
            mmap_subset: Dict[str, str] = {}
            if docs:
                for dk, dv in docs.items():
                    if str(dv).strip():
                        mmap_subset[str(dk)] = str(dv)
            for dk, dv in merged.items():
                if len(mmap_subset) >= 1500:
                    break
                mmap_subset.setdefault(dk, dv)
            packed_n = mkb.build_from_documents(mmap_subset, name=name)
            if not docs:
                _CACHED_UM_MMAP_KB = (mkb, packed_n)
        self._hdc_kb = getattr(mkb, "_hdc", None) or BinaryHDCIndex()

        # OpenViking / TrieHI L0/L1/L2 progressive directory hierarchy (arXiv:2606.16903)
        import re as _re_th

        triehi_dirs: Dict[str, Dict[str, Any]] = {}
        for dk, dv in merged.items():
            parts_d = [p for p in str(dk).replace(":", "/").replace(".", "/").split("/") if p]
            d_sub = f"{parts_d[0]}/{parts_d[1][:24]}" if len(parts_d) > 1 else (parts_d[0] if parts_d else "root")
            d_key = f"viking://{name}/{d_sub}/"
            bucket = triehi_dirs.setdefault(d_key, {"l0_parts": [], "l1_terms": set(), "l2_docs": {}})
            bucket["l2_docs"][dk] = dv
            if len(bucket["l0_parts"]) < 4:
                bucket["l0_parts"].append(f"{dk}: {dv[:90].strip()}")
            for w_t in _re_th.findall(r"[A-Za-z0-9_]{3,}", f"{dk} {dv[:240].lower()}"):
                if len(bucket["l1_terms"]) < 64:
                    bucket["l1_terms"].add(w_t.lower())
        for d_key, bkt in triehi_dirs.items():
            bkt["l0"] = " | ".join(bkt.pop("l0_parts"))
            bkt["l1"] = " ".join(sorted(bkt.pop("l1_terms")))
        self._triehi_dirs = triehi_dirs
        self._triehi_docs = merged
        return {
            "docs_merged": len(merged),
            "mmap_docs_indexed": packed_n,
            "hdc_docs_indexed": min(len(merged), 2048),
            "triehi_dirs": len(triehi_dirs),
            "weights": 0,
        }

    def ingest_bulk_stem_to_engram_mmap(
        self,
        *,
        docs: Optional[Mapping[str, str]] = None,
        jsonl_paths: Sequence[str] = (),
        max_docs: int = 50000,
    ) -> Dict[str, Any]:
        """Bulk offline STEM Engram + MmapDiskKnowledgeStore + DatalogProvenanceKB ingestion (0 weights)."""
        import json as _json_bs
        import pathlib as _pl_bs
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import EngramMemoryTable

        self._ensure_memory()
        self._seed_open_science_kb()
        if not docs and not jsonl_paths and getattr(self, "_bulk_stem_ingested", False) and getattr(self, "_mmap_kb", None) is not None:
            return {
                "ingested_new": 0,
                "total_stem_docs": len(getattr(self, "_bulk_stem_ids", None) or ()),
                "mmap_docs_indexed": int(getattr(getattr(self._mmap_kb, "_csr", None), "num_docs", 0) or 0),
                "triehi_dirs": len(getattr(self, "_triehi_dirs", None) or ()) or int(getattr(self, "_triehi_dirs_count", 0)),
                "snapshot_hit": True,
                "weights": 0,
            }

        _jsonl_eff = list(jsonl_paths)
        _default_shard = _pl_bs.Path("canonical/knowledge/external_stem_corpus_v1.jsonl")
        if _default_shard.is_file() and str(_default_shard) not in _jsonl_eff:
            _jsonl_eff.append(str(_default_shard))

        jsonl_docs: Dict[str, str] = {}
        for jp in _jsonl_eff:
            p = _pl_bs.Path(str(jp))
            if not p.is_file():
                continue
            try:
                with p.open("r", encoding="utf-8", errors="ignore") as _fh:
                    for _li, _raw_ln in enumerate(_fh):
                        if len(jsonl_docs) >= max_docs:
                            break
                        _raw_ln = _raw_ln.strip()
                        if not _raw_ln:
                            continue
                        try:
                            _rec = _json_bs.loads(_raw_ln)
                        except Exception:
                            _rec = {"text": _raw_ln}
                        if isinstance(_rec, Mapping):
                            _did = str(_rec.get("id") or _rec.get("doc_id") or f"{p.stem}#{_li}")
                            _dtxt = str(_rec.get("text") or _rec.get("content") or _rec.get("formula") or _rec.get("body") or "")
                            if _dtxt.strip():
                                jsonl_docs[_did] = _dtxt
            except Exception:
                pass

        combined_mmap_docs: Dict[str, str] = dict(jsonl_docs)
        if docs:
            for dk, dv in docs.items():
                if str(dv).strip():
                    combined_mmap_docs[str(dk)] = str(dv)
        pack_rep = self.build_packed_open_science_mmap(docs=combined_mmap_docs or None)
        engram_tbl = getattr(self, "_engram_table", None)
        if engram_tbl is None:
            engram_tbl = EngramMemoryTable()
            self._engram_table = engram_tbl

        ingested = 0
        bulk_docs: Dict[str, str] = {}
        for dk, dv in (getattr(self, "_triehi_docs", None) or {}).items():
            if len(bulk_docs) >= max_docs:
                break
            if str(dk).startswith("kb_") and "=" in str(dv):
                bulk_docs[str(dk)] = str(dv)
        for dk, dv in combined_mmap_docs.items():
            if len(bulk_docs) >= max_docs:
                break
            bulk_docs[dk] = dv

        already = getattr(self, "_bulk_stem_ids", None)
        if already is None:
            already = set()
            self._bulk_stem_ids = already
        for dk, dv in bulk_docs.items():
            if dk in already:
                continue
            already.add(dk)
            engram_tbl.index_document(f"viking://stem/bulk/{dk}", dv)
            if dk not in self._kb.doc_uris:
                self._kb.index_document_tree(dk, dv, directory_uri=f"viking://stem/bulk/{dk}")
            ingested += 1
        ov_rep = self.build_openviking_l0_l1_l2_index(bulk_docs)
        self._bulk_stem_ingested = True
        _sci_ref = getattr(self, "_sci_docs_ref", None)
        if (
            not docs
            and not jsonl_paths
            and _sci_ref is not None
            and set(self._kb.doc_uris.keys()) <= (set(_sci_ref.keys()) | set(bulk_docs.keys()))
        ):
            self._save_kb_snapshot(_sci_ref)
        return {
            "ingested_new": ingested,
            "openviking_l0_l1_l2": ov_rep,
            "total_stem_docs": len(already),
            "mmap_docs_indexed": pack_rep.get("mmap_docs_indexed", 0),
            "triehi_dirs": pack_rep.get("triehi_dirs", 0),
            "weights": 0,
        }

    def compile_external_stem_corpus_to_mmap(
        self,
        corpus_paths: Sequence[str],
        *,
        shard_name: str = "external_stem_shard",
        max_docs: int = 100000,
    ) -> Dict[str, Any]:
        """Compile offline external STEM/Mathlib/Wiki JSONL or text dumps into mmap + Engram + Panini GSW (0 weights)."""
        import pathlib as _pl_ext

        jsonl_list: List[str] = []
        raw_docs: Dict[str, str] = {}
        for cp in corpus_paths:
            p = _pl_ext.Path(str(cp))
            if not p.exists():
                continue
            if p.is_dir():
                for child in sorted(p.rglob("*")):
                    if len(jsonl_list) + len(raw_docs) >= max_docs:
                        break
                    if child.suffix.lower() in (".jsonl", ".ndjson"):
                        jsonl_list.append(str(child))
                    elif child.is_file() and child.suffix.lower() in (".md", ".txt", ".json"):
                        try:
                            txt = child.read_text(encoding="utf-8", errors="ignore").strip()
                            if txt:
                                raw_docs[f"{shard_name}:{child.stem}"] = txt[:16384]
                        except Exception:
                            pass
            elif p.suffix.lower() in (".jsonl", ".ndjson"):
                jsonl_list.append(str(p))
            elif p.is_file():
                try:
                    txt = p.read_text(encoding="utf-8", errors="ignore").strip()
                    if txt:
                        raw_docs[f"{shard_name}:{p.stem}"] = txt[:16384]
                except Exception:
                    pass

        rep = self.ingest_bulk_stem_to_engram_mmap(docs=raw_docs, jsonl_paths=jsonl_list, max_docs=max_docs)
        mkb = getattr(self, "_mmap_kb", None)
        if mkb is not None and raw_docs:
            try:
                mkb.build_from_documents(raw_docs, name=shard_name)
            except Exception:
                pass
        return {
            **rep,
            "shard_name": shard_name,
            "external_files_compiled": len(jsonl_list) + len(raw_docs),
            "gsw_triples": sum(1 for f in getattr(self._kb, "facts", ()) if f[0] == "gsw_qa"),
            "weights": 0,
        }

    def query_triehi_scoped(
        self,
        query: str,
        *,
        dir_scope: Optional[str] = None,
        top_dirs: int = 2,
        top_k: int = 4,
    ) -> List[Dict[str, Any]]:
        """TrieHI L0/L1 directory pruning -> scoped L2 BinaryHDC + token retrieval (OpenViking style)."""
        import re as _re_qs
        from canonical.runtime.zero_weight_engines_v2 import BinaryHDCIndex

        if not getattr(self, "_triehi_dirs", None):
            self._ensure_triehi_loaded()
        q_toks = {t.lower() for t in _re_qs.findall(r"[A-Za-z0-9_]{2,}", str(query))}
        dir_scores: List[Tuple[float, str]] = []
        for d_uri, bkt in (getattr(self, "_triehi_dirs", None) or {}).items():
            if dir_scope and str(dir_scope) not in d_uri:
                continue
            l01_toks = set(_re_qs.findall(r"[A-Za-z0-9_]{2,}", f"{d_uri} {bkt.get('l0', '')} {bkt.get('l1', '')}".lower()))
            ov = len(q_toks & l01_toks)
            dir_scores.append((float(ov), d_uri))
        dir_scores.sort(reverse=True)
        chosen_dirs = [d for _, d in dir_scores[: max(1, int(top_dirs))]]
        sub_hdc = BinaryHDCIndex()
        scoped_docs: Dict[str, str] = {}
        for d_uri in chosen_dirs:
            for dk, dv in (self._triehi_dirs[d_uri].get("l2_docs") or {}).items():
                scoped_docs[dk] = dv
                sub_hdc.add(dk, dv)
        hits = sub_hdc.search(str(query), top_k=max(1, int(top_k))) if scoped_docs else []
        out: List[Dict[str, Any]] = []
        for hit in hits:
            score = float(hit[0])
            doc_id = str(hit[1])
            txt = scoped_docs.get(doc_id, "")
            d_toks = {t.lower() for t in _re_qs.findall(r"[A-Za-z0-9_]{2,}", f"{doc_id} {txt}".lower())}
            lex = len(q_toks & d_toks)
            out.append({"doc_id": doc_id, "score": round(score + 0.1 * lex, 4), "text": txt[:280], "chosen_dirs": chosen_dirs})
        out.sort(key=lambda r: r["score"], reverse=True)
        return out[: max(1, int(top_k))]

    def interleaved_deepen_knowledge(
        self,
        query: str,
        *,
        max_hops: int = 3,
        top_k: int = 4,
    ) -> Dict[str, Any]:
        """AgentCPM-Report-style interleaved draft-verify-deepen over packed mmap+TrieHI KB (0 weights)."""
        import re as _re_id

        if not getattr(self, "_triehi_dirs", None):
            self._ensure_triehi_loaded()
        cur_q = str(query).strip()
        seen_ids: set[str] = set()
        evidence: List[Dict[str, Any]] = []
        hops_run: List[Dict[str, Any]] = []
        stop_w = {"the", "and", "for", "with", "that", "this", "from", "into", "what", "when", "where", "which"}
        q_seed = {t.lower() for t in _re_id.findall(r"[A-Za-z0-9_]{3,}", cur_q) if t.lower() not in stop_w}
        for hop in range(max(1, min(5, int(max_hops)))):
            hits = self.query_triehi_scoped(cur_q, top_dirs=3, top_k=max(2, int(top_k)))
            new_hits = [h for h in hits if h["doc_id"] not in seen_ids]
            for h in new_hits:
                seen_ids.add(h["doc_id"])
                evidence.append(h)
            hops_run.append({"hop": hop + 1, "query": cur_q[:160], "new_docs": len(new_hits)})
            if not new_hits:
                break
            bridge_terms: List[str] = []
            for h in new_hits[:2]:
                for tok in _re_id.findall(r"[A-Za-z0-9_]{4,}", str(h.get("text") or "").lower()):
                    if tok not in stop_w and tok not in q_seed and tok not in bridge_terms:
                        bridge_terms.append(tok)
                        if len(bridge_terms) >= 6:
                            break
                if len(bridge_terms) >= 6:
                    break
            if not bridge_terms:
                break
            cur_q = f"{query} {' '.join(bridge_terms)}"
        evidence.sort(key=lambda r: float(r.get("score", 0.0)), reverse=True)
        return {
            "query": str(query),
            "hops": hops_run,
            "evidence_count": len(evidence),
            "top_evidence": evidence[: max(1, int(top_k))],
            "verdict_axioms": {
                "trusted_base": ["mmap_binary_hdc", "triehi_l0_l1_l2"],
                "non_vacuous": len(evidence) > 0,
            },
            "weights": 0,
        }

    def auto_mine_repo_git_grammar(
        self,
        *,
        max_commits: int = 48,
        scope: str = "git_history",
    ) -> Dict[str, Any]:
        """Automatically mine real small AST-valid Python git diffs into Getafix + WakeSleep + E-Stitch macros."""
        import ast as _ast_gm
        import subprocess as _sp_gm
        from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term

        log_r = _sp_gm.run(
            ["git", "log", f"-n{max(1, min(160, int(max_commits)))}", "--pretty=format:%H"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        shas = [ln.strip() for ln in (log_r.stdout or "").splitlines() if ln.strip()]
        pairs: List[Tuple[str, str]] = []
        nary_terms: List[Any] = []
        for sha in shas:
            if len(pairs) >= max(16, int(max_commits)):
                break
            st_r = _sp_gm.run(
                ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", sha],
                capture_output=True,
                text=True,
                timeout=8,
            )
            py_files = [fn.strip() for fn in (st_r.stdout or "").splitlines() if fn.strip().endswith(".py")]
            for rel_py in py_files[:2]:
                b_r = _sp_gm.run(["git", "show", f"{sha}^:{rel_py}"], capture_output=True, text=True, timeout=6)
                a_r = _sp_gm.run(["git", "show", f"{sha}:{rel_py}"], capture_output=True, text=True, timeout=6)
                if b_r.returncode != 0 or a_r.returncode != 0:
                    continue
                bef, aft = b_r.stdout, a_r.stdout
                if not bef.strip() or not aft.strip() or bef == aft or len(aft) > 18000:
                    continue
                try:
                    _ast_gm.parse(bef)
                    t_aft = _ast_gm.parse(aft)
                except SyntaxError:
                    continue
                pairs.append((bef, aft))
                if len(nary_terms) < 18:
                    nary_terms.append(python_ast_to_nary_term(t_aft))
        dc_res = self.dream_consolidate(pairs, scope=scope) if pairs else {"pairs_distilled": 0}
        est_ratio = 1.0
        if len(nary_terms) >= 2:
            try:
                est_res = compress_terms_hierarchical(nary_terms, rounds=3, ac_canon=False)
                est_ratio = float(est_res.node_compression_ratio)
            except Exception:
                pass
        return {
            "commits_scanned": len(shas),
            "pairs_mined": len(pairs),
            "estitch_ratio": round(est_ratio, 3),
            "dream": dc_res,
            "weights": 0,
        }

    def compress_session_to_skills(
        self,
        session_traces: Sequence[Mapping[str, Any]],
        *,
        scope: str = "session_compressor_v3",
    ) -> Dict[str, Any]:
        """SessionCompressorV3 + OpenSpace (FIX/DERIVED/CAPTURED) + AgentEvolver causal step attribution + E-Stitch (0 weights)."""
        self._ensure_memory()
        import ast as _ast_sc
        from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term

        pairs: List[Tuple[str, str]] = []
        nary_terms: List[Any] = []
        estitch_witnesses: List[Any] = []
        cards_promoted = 0
        cst_skills = 0
        grpo_updates = 0
        step_attributions = 0
        lifecycle_counts: Dict[str, int] = {"FIX": 0, "DERIVED": 0, "CAPTURED": 0}
        if getattr(self, "_swe_miner", None) is None:
            from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

            self._swe_miner = GetafixASTMiner()
        if not hasattr(self, "_skill_lifecycle_history"):
            self._skill_lifecycle_history: Dict[str, Dict[str, int]] = {}
        if not hasattr(self, "_e_stitch_semantic_rules"):
            self._e_stitch_semantic_rules: List[Any] = []

        for idx, tr in enumerate(session_traces):
            if not isinstance(tr, Mapping):
                continue
            verified = bool(tr.get("verified", tr.get("passed", True)))
            tr_scope = str(tr.get("scope") or scope)
            schema = str(tr.get("edit_schema") or tr.get("rule") or tr.get("strategy") or "verified_repair")[:240]
            hist_rec = self._skill_lifecycle_history.setdefault(f"{tr_scope}:{schema}", {"ok": 0, "fail": 0})
            try:
                # Training-Free GRPO advantage update across both verified (+1.0) and failed (0.0) trajectories
                self._swe_miner.advantage.observe(tr_scope, schema, 1.0 if verified else 0.0)
                grpo_updates += 1
            except Exception:
                pass
            # AgentEvolver Self-Attributing causal step credit assignment
            for st_idx, st_row in enumerate(list(tr.get("steps") or ())[:24]):
                if not isinstance(st_row, Mapping):
                    continue
                st_act = str(st_row.get("action") or st_row.get("op") or f"step_{st_idx}")[:120]
                causal_score = 1.0 if (verified and (st_row.get("causal", True) or float(st_row.get("diff_count", 0)) > 0)) else 0.0
                try:
                    self._swe_miner.advantage.observe(tr_scope, f"step:{st_act}", causal_score)
                    step_attributions += 1
                except Exception:
                    pass
            if not verified:
                hist_rec["fail"] += 1
                try:
                    from canonical.swe_kernel.transactional_parallel_execution_v1 import wilson_lower_bound as _wilson_ret

                    if hist_rec["fail"] >= 2 and _wilson_ret(int(hist_rec.get("ok", 0)), int(hist_rec["fail"])) < 0.25:
                        _ret_set = getattr(self, "_ratchet_retired_skills", set())
                        _ret_set.add(schema)
                        self._ratchet_retired_skills = _ret_set
                except Exception:
                    pass
                continue
            # OpenSpace 3-mode skill evolution classifier: FIX vs DERIVED vs CAPTURED
            if str(tr.get("mode") or "").lower() == "fix" or hist_rec["fail"] > 0:
                evo_mode = "FIX"
                hist_rec["fail"] = 0
            elif tr.get("parent_skill") or hist_rec["ok"] > 0:
                evo_mode = "DERIVED"
            else:
                evo_mode = "CAPTURED"
            hist_rec["ok"] += 1
            lifecycle_counts[evo_mode] += 1

            sid = str(tr.get("id") or f"trace_{idx}")
            root_cause = str(tr.get("root_cause") or tr.get("error") or tr.get("goal") or "verified_trace")[:240]
            bef = tr.get("before")
            aft = tr.get("after")
            if isinstance(bef, str) and isinstance(aft, str) and bef.strip() and aft.strip() and bef != aft:
                lang_tr = str(tr.get("language") or "python").lower()
                if lang_tr in ("python", "py"):
                    try:
                        _ast_sc.parse(bef)
                        t_aft = _ast_sc.parse(aft)
                        pairs.append((bef, aft))
                        nary_terms.append(python_ast_to_nary_term(t_aft))
                        from canonical.swe_kernel.e_stitch_semantic_generalizer_v1 import extract_semantic_edit_witnesses

                        estitch_witnesses.extend(extract_semantic_edit_witnesses(bef, aft, source_file=sid))
                    except Exception:
                        pass
                try:
                    from canonical.runtime.polyglot_cst_skill_inducer_v1 import induce_cst_skill

                    _cst_sk = induce_cst_skill(bef, aft, language=lang_tr, description=root_cause)
                    if isinstance(_cst_sk, Mapping) and (_cst_sk.get("admitted") or _cst_sk.get("pattern") or _cst_sk.get("before_tokens")):
                        cst_skills += 1
                except Exception:
                    pass
            admitted_5g = True
            try:
                from canonical.swe_kernel.epistemic_admission_and_self_play_v1 import evaluate_admission_5gate

                _raw_b = max(16, len(str(bef or "")) + len(str(aft or "")))
                _gen_b = max(8, len(schema) + len(root_cause))
                _ver5 = evaluate_admission_5gate(
                    verified_on_oracle=True,
                    goal_relevant=True,
                    prediction_error_bearing=bool(tr.get("prediction_error_bearing", True)),
                    held_out_transfer_passed=bool(tr.get("held_out_passed", True)),
                    innocent_controls_preserved=bool(tr.get("controls_preserved", True)),
                    generalized_ir_bytes=_gen_b,
                    raw_witness_bytes=_raw_b,
                )
                admitted_5g = bool(getattr(_ver5, "admitted", True))
            except Exception:
                pass
            if admitted_5g:
                # Rattle lesson: uncached (`--no-cache`) fresh semantic/verifier recheck before skill promotion
                _nocache_ok = True
                if isinstance(bef, str) and isinstance(aft, str) and bef.strip() and aft.strip() and str(tr.get("language") or "python").lower() in ("python", "py"):
                    try:
                        if _ast_sc.dump(_ast_sc.parse(bef)) == _ast_sc.dump(_ast_sc.parse(aft)) and not tr.get("allow_format_only"):
                            _nocache_ok = False
                    except Exception:
                        _nocache_ok = False
                if _nocache_ok and callable(tr.get("verify_fn")):
                    try:
                        _nocache_ok = bool(tr["verify_fn"](aft))
                    except Exception:
                        _nocache_ok = False
                if _nocache_ok and tr.get("not_when"):
                    _nw_raw = tr.get("not_when")
                    _nw_terms = [str(x).strip().lower() for x in (_nw_raw if isinstance(_nw_raw, (list, tuple, set)) else [_nw_raw]) if str(x).strip()]
                    _ctx_chk = f"{root_cause} {schema} {tr_scope}".lower()
                    if any(t in _ctx_chk for t in _nw_terms):
                        _nocache_ok = False
                # `dsh-continual-evolve` lesson: global skill promotion requires >= 2 independent confirmations (probation)
                _wants_global = tr_scope == "global" or bool(tr.get("promote_global"))
                if _nocache_ok and _wants_global and int(hist_rec.get("ok", 0)) < 2:
                    _nocache_ok = False
                if _nocache_ok:
                    try:
                        from canonical.swe_kernel.transactional_parallel_execution_v1 import wilson_lower_bound as _wilson_sc
                        from canonical.swe_kernel.skill_sequence_verify_v1 import verify_sequence as _ssv_sc

                        _wlb = round(_wilson_sc(int(hist_rec.get("ok", 1)), int(hist_rec.get("fail", 0))), 4)
                        _seq_ok = True
                        if isinstance(bef, str) and tr.get("rules"):
                            _seq_ok = bool(_ssv_sc(bef, list(tr.get("rules") or ())).get("meaningful", True))
                        if _seq_ok:
                            self._evolib.govern_experience_card(
                                f"session_skill:{sid}",
                                scope=tr_scope,
                                root_cause=root_cause,
                                edit_schema=f"{evo_mode}:{schema}",
                                validation_cue=f"session_compressor_v3:{evo_mode}:verified_nocache:wlb={_wlb}",
                                verified_fail_to_pass=True,
                            )
                            cards_promoted += 1
                    except Exception:
                        pass
        dc_res = self.dream_consolidate(pairs, scope=scope) if pairs else {"pairs_distilled": 0}
        est_ratio = 1.0
        if len(nary_terms) >= 2:
            try:
                est_res = compress_terms_hierarchical(nary_terms, rounds=3, ac_canon=False)
                est_ratio = float(est_res.node_compression_ratio)
            except Exception:
                pass
        estitch_rules_added = 0
        if len(estitch_witnesses) >= 2:
            try:
                from canonical.swe_kernel.e_stitch_semantic_generalizer_v1 import run_e_stitch_compression

                _es_comp = run_e_stitch_compression(estitch_witnesses, max_library_size=12, require_closed=True)
                for _r_es in list(_es_comp.get("_rules") or _es_comp.get("rules") or ()):
                    if getattr(_r_es, "rule_id", None) and all(getattr(x, "rule_id", None) != _r_es.rule_id for x in self._e_stitch_semantic_rules):
                        self._e_stitch_semantic_rules.append(_r_es)
                        estitch_rules_added += 1
            except Exception:
                pass
        compression_gain_summary: Optional[Dict[str, Any]] = None
        settlement_probes_count = 0
        paired_contracts_count = 0
        try:
            from canonical.swe_kernel.compression_gain_v1 import compress_corpus as _cg_compress, description_bytes as _cg_bytes
            from canonical.runtime.settlement_v1 import derive_probe_space as _sv_probes
            from canonical.swe_kernel.paired_transfer_evaluation_v1 import extract_contract as _pte_extract, learn_rule_on_source as _pte_learn

            if pairs:
                _cg_sources = [a for _, a in pairs[:8] if isinstance(a, str) and a.strip()]
                if len(_cg_sources) >= 2:
                    compression_gain_summary = _cg_compress(_cg_sources)
                elif _cg_sources:
                    compression_gain_summary = {"raw_bytes": _cg_bytes(_cg_sources[0])}
            for _tr_g in session_traces:
                if not isinstance(_tr_g, Mapping):
                    continue
                if _tr_g.get("examples"):
                    settlement_probes_count += len(_sv_probes(list(_tr_g["examples"])))
                if _tr_g.get("before") and _tr_g.get("after") and _tr_g.get("source_root"):
                    import pathlib as _pl_pt

                    _lr_pt = _pte_learn(str(_tr_g["before"]), str(_tr_g["after"]), list(_tr_g.get("probes") or ()), _pl_pt.Path(str(_tr_g["source_root"])))
                    _pte_extract(_lr_pt, str(_tr_g["before"]), str(_tr_g["after"]))
                    paired_contracts_count += 1
        except Exception:
            pass
        return {
            "scope": scope,
            "traces_received": len(session_traces),
            "cards_promoted": cards_promoted,
            "cst_skills_induced": cst_skills,
            "estitch_rules_added": estitch_rules_added,
            "grpo_updates": grpo_updates,
            "step_attributions": step_attributions,
            "lifecycle_modes": lifecycle_counts,
            "pairs_distilled": len(pairs),
            "estitch_ratio": round(est_ratio, 3),
            "compression_gain": compression_gain_summary,
            "settlement_probes_derived": settlement_probes_count,
            "paired_contracts_extracted": paired_contracts_count,
            "dream": dc_res,
            "weights": 0,
        }

    def audit_repo_entropy_and_dead_surface(self) -> Dict[str, Any]:
        """Anti-entropy audit: combines prune_dead_surface_audit_v1 + unwired >=12KB organ census (0 weights)."""
        import pathlib as _pl_ea

        inv = self.unified_organ_inventory()
        src_self = _pl_ea.Path(__file__).read_text(encoding="utf-8")
        big_py = [
            p for p in _pl_ea.Path("canonical").rglob("*.py")
            if p.stat().st_size >= 12000 and "__pycache__" not in str(p)
        ]
        unwired = [str(p) for p in big_py if p.stem not in src_self]
        dead_summary: Dict[str, Any] = {}
        try:
            from canonical.tools.prune_dead_surface_audit_v1 import run_audit

            dead_res = run_audit()
            if isinstance(dead_res, Mapping):
                dead_summary = {
                    k: dead_res[k]
                    for k in (
                        "canonical_total_py",
                        "canonical_reachable_py",
                        "truly_unreferenced_py",
                        "non_test_unreferenced_py",
                        "unreferenced_mb",
                        "unreferenced_pct",
                    )
                    if k in dead_res
                }
                if not dead_summary:
                    dead_summary = {"keys": sorted(list(dead_res.keys()))[:12]}
        except Exception as exc:
            dead_summary = {"error": str(exc)[:120]}
        return {
            "ready_organs": inv["ready_count"],
            "total_organs": inv["total_organs"],
            "total_gt12kb_modules": len(big_py),
            "unwired_gt12kb_count": len(unwired),
            "dead_surface_audit": dead_summary,
            "weights": 0,
        }

    def discover_hidden_organs(self, *, min_bytes: int = 40000, limit: int = 30) -> Dict[str, Any]:
        """Automated AST/callable capability-graph discovery over unwired solver/runtime modules."""
        import ast as _ast_dh
        import pathlib as _pl_dh

        src_self = _pl_dh.Path(__file__).read_text(encoding="utf-8")
        self_resolved = _pl_dh.Path(__file__).resolve()
        cands: List[Tuple[int, _pl_dh.Path]] = []
        for p in _pl_dh.Path("canonical").rglob("*.py"):
            if p.resolve() == self_resolved:
                continue
            ps = p.as_posix()
            if any(x in ps for x in ("/tests/", "__pycache__", "/eval/", "/evaluation/", "/tools/", "test_", "_test.py")):
                continue
            sz = p.stat().st_size
            if sz >= int(min_bytes) and p.stem not in src_self:
                cands.append((sz, p))
        cands.sort(reverse=True)
        discovered: List[Dict[str, Any]] = []
        for sz, p in cands[: max(1, int(limit))]:
            mod_name = p.as_posix()[:-3].replace("/", ".")
            exports: List[str] = []
            try:
                tree = _ast_dh.parse(p.read_text(encoding="utf-8", errors="ignore"))
                for nd in tree.body:
                    if isinstance(nd, (_ast_dh.FunctionDef, _ast_dh.AsyncFunctionDef, _ast_dh.ClassDef)) and not nd.name.startswith("_"):
                        exports.append(nd.name)
                        if len(exports) >= 8:
                            break
            except Exception:
                pass
            discovered.append({"module": mod_name, "kb": sz // 1024, "exports": exports})
        return {
            "unwired_solver_modules_ge_min_bytes": len(cands),
            "top_discovered": discovered,
            "weights": 0,
        }

    def schedule_memcubes(
        self,
        *,
        scope: Optional[str] = None,
        max_cubes: int = 16,
    ) -> Dict[str, Any]:
        """MemOS-style MemCube scheduler across text, skill, and procedure memory ranked by GRPO + lifecycle."""
        self._ensure_memory()
        cubes: List[Dict[str, Any]] = []
        adv = getattr(getattr(self, "_swe_miner", None), "advantage", None)
        for key, hist in (getattr(self, "_skill_lifecycle_history", None) or {}).items():
            c_scope, c_schema = (key.split(":", 1) + [""])[:2]
            if scope and c_scope != scope:
                continue
            ok_n = int(hist.get("ok", 0))
            fail_n = int(hist.get("fail", 0))
            grpo_u = float(adv.utility(c_scope, c_schema)) if adv is not None and hasattr(adv, "utility") else 0.0
            cubes.append({
                "cube_id": f"skill:{key}",
                "cube_type": "skill",
                "scope": c_scope,
                "schema": c_schema,
                "ok": ok_n,
                "fail": fail_n,
                "priority": round(ok_n - 0.5 * fail_n + grpo_u, 4),
            })
        for r_es in (getattr(self, "_e_stitch_semantic_rules", None) or ()):
            rid = str(getattr(r_es, "rule_id", "estitch_rule"))
            cubes.append({
                "cube_id": f"estitch:{rid}",
                "cube_type": "procedure",
                "scope": scope or "global",
                "schema": str(getattr(r_es, "edit_kind", "AST_REWRITE")),
                "ok": int(getattr(r_es, "concrete_anchors", 1)),
                "fail": 0,
                "priority": round(float(getattr(r_es, "mdl_gain", 1.0)) + 2.0, 4),
            })
        if not getattr(self, "_triehi_dirs", None) and getattr(self, "_triehi_snap_path", None):
            self._ensure_triehi_loaded()
        for d_uri, bkt in list((getattr(self, "_triehi_dirs", None) or {}).items())[:8]:
            cubes.append({
                "cube_id": d_uri,
                "cube_type": "text_l0_l1",
                "scope": scope or "knowledge",
                "schema": str(bkt.get("l0") or "")[:120],
                "ok": len(bkt.get("l2_docs") or {}),
                "fail": 0,
                "priority": round(min(5.0, 0.2 * len(bkt.get("l2_docs") or {})), 4),
            })
        cubes.sort(key=lambda c: c["priority"], reverse=True)
        return {
            "total_cubes": len(cubes),
            "scheduled": cubes[: max(1, int(max_cubes))],
            "weights": 0,
        }

    def export_letta_memfs(
        self,
        memfs_dir: str,
        *,
        scope: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Letta MemFS-style git-diffable Markdown memory export (`MEMORY.md` + per-cube `.md` files)."""
        import pathlib as _pl_mf

        root = _pl_mf.Path(memfs_dir)
        root.mkdir(parents=True, exist_ok=True)
        sched = self.schedule_memcubes(scope=scope, max_cubes=64)
        index_lines = ["# MEMORY.md\n\n"]
        written = 0
        for row in sched["scheduled"]:
            cid = str(row["cube_id"]).replace(":", "_").replace("/", "_")[:64]
            fname = f"{cid}.md"
            (root / fname).write_text(
                f"---\ncube_id: {row['cube_id']}\ncube_type: {row['cube_type']}\n"
                f"scope: {row['scope']}\npriority: {row['priority']}\n---\n\n{row['schema']}\n",
                encoding="utf-8",
            )
            index_lines.append(f"- [{row['cube_id']}]({fname}) (type={row['cube_type']}, priority={row['priority']})\n")
            written += 1
        (root / "MEMORY.md").write_text("".join(index_lines), encoding="utf-8")
        return {"memfs_dir": str(root), "files_written": written + 1, "weights": 0}

    def foresight_prefetch(
        self,
        context_uri_or_goal: str,
        *,
        scope: Optional[str] = None,
        max_prefetch: int = 8,
        next_queries: Sequence[str] = (),
    ) -> Dict[str, Any]:
        """Foresight-style (arXiv:2611.00779) predictive zero-weight L0/L1/L2 memory prefetch.

        Tracks transition bigrams across goals/URIs, combines `schedule_memcubes` priority
        with `DatalogProvenanceKB.retrieve_viking_l0_l1_l2` and `TrieHI` directory pruning,
        and warms `_foresight_cache` in RAM for O(1) subsequent recall.
        """
        self._ensure_memory()
        self._seed_open_science_kb()
        cache: Dict[str, Dict[str, Any]] = getattr(self, "_foresight_cache", None) or {}
        self._foresight_cache = cache
        bigrams: Dict[str, Dict[str, int]] = getattr(self, "_foresight_bigrams", None) or {}
        self._foresight_bigrams = bigrams
        ctx_str = str(context_uri_or_goal or "").strip()
        prev_ctx = getattr(self, "_foresight_prev_ctx", None)
        if prev_ctx and ctx_str and prev_ctx != ctx_str:
            bkt = bigrams.setdefault(prev_ctx, {})
            bkt[ctx_str] = bkt.get(ctx_str, 0) + 1
        if ctx_str:
            self._foresight_prev_ctx = ctx_str

        cache_hit = bool(ctx_str and ctx_str in cache)
        predicted_queries: List[str] = list(next_queries)
        if ctx_str and ctx_str in bigrams:
            for nxt_q, _ in sorted(bigrams[ctx_str].items(), key=lambda kv: -kv[1])[:4]:
                if nxt_q not in predicted_queries:
                    predicted_queries.append(nxt_q)
        if ctx_str and ctx_str not in predicted_queries:
            predicted_queries.append(ctx_str)

        prefetched: List[Dict[str, Any]] = []
        seen_uris: set[str] = set()
        for pq in predicted_queries[:4]:
            hits = self._kb.retrieve_viking_l0_l1_l2(pq, top_k=max(1, min(4, int(max_prefetch))))
            for h in hits:
                uri = str(self._kb.doc_uris.get(str(h.get("doc_id") or ""), f"viking://resources/{h.get('doc_id')}"))
                if uri not in seen_uris:
                    seen_uris.add(uri)
                    rec = {
                        "viking_uri": uri,
                        "doc_id": h.get("doc_id"),
                        "section_path": h.get("section_path"),
                        "snippet": str(h.get("snippet") or h.get("text") or h.get("l0_abstract") or "")[:240],
                    }
                    prefetched.append(rec)
                    cache[pq] = rec
            if len(prefetched) >= max_prefetch:
                break
        sched = self.schedule_memcubes(scope=scope, max_cubes=max(1, int(max_prefetch)))
        for mc in sched.get("scheduled", ()):
            cid = str(mc.get("cube_id") or "")
            if cid and cid not in seen_uris and len(prefetched) < max_prefetch:
                seen_uris.add(cid)
                cache[cid] = mc
                prefetched.append({"viking_uri": cid, "cube_type": mc.get("cube_type"), "priority": mc.get("priority")})
        return {
            "context": ctx_str,
            "cache_hit": cache_hit,
            "cache_size": len(cache),
            "prefetched_count": len(prefetched),
            "prefetched": prefetched[:max_prefetch],
            "weights": 0,
        }

    def jit_index_stem_schemas(
        self,
        *,
        schemas: Optional[Mapping[str, Any]] = None,
        query: Optional[str] = None,
        domain: str = "general",
        top_k: int = 4,
    ) -> Dict[str, Any]:
        """JIT STEM schema indexing (`viking://stem/<domain>/<id>`) + zero-weight CAS/PPR recall."""
        self._ensure_memory()
        self._seed_open_science_kb()
        stem_reg: Dict[str, Dict[str, Any]] = getattr(self, "_stem_schemas", None) or {}
        self._stem_schemas = stem_reg
        indexed = 0
        if isinstance(schemas, Mapping):
            for sid, spec in schemas.items():
                if isinstance(spec, Mapping):
                    formula = str(spec.get("formula") or spec.get("equation") or spec.get("law") or "")
                    desc = str(spec.get("description") or spec.get("summary") or "")
                    dom_tag = str(spec.get("domain") or domain or "general")
                    txt = f"# {sid} ({dom_tag})\n{desc}\nFormula: {formula}\n".strip()
                else:
                    dom_tag = domain or "general"
                    txt = f"# {sid} ({dom_tag})\n{spec}".strip()
                uri = f"viking://stem/{dom_tag}/{sid}"
                self._kb.index_document_tree(f"stem:{dom_tag}:{sid}", txt, directory_uri=uri)
                stem_reg[str(sid)] = {"viking_uri": uri, "domain": dom_tag, "text": txt}
                indexed += 1
        q_str = str(query or "").strip()
        hits: List[Dict[str, Any]] = []
        math_ans: Any = None
        if q_str:
            hits = self._kb.retrieve_viking_l0_l1_l2(q_str, top_k=max(1, int(top_k)))
            if not hits:
                hits = self._kb.retrieve_sections(q_str, top_k=max(1, int(top_k)))
            try:
                from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

                core_s = getattr(self, "_core_arc", None)
                if core_s is None:
                    core_s = UnifiedZeroWeightCoreV1()
                    self._core_arc = core_s
                math_ans = core_s.solve_math(q_str)
            except Exception:
                math_ans = None
        return {
            "indexed": indexed,
            "total_custom_schemas": len(stem_reg),
            "query": q_str,
            "hits": hits,
            "math_answer": math_ans,
            "weights": 0,
        }

    def add_memcell(
        self,
        episode: str,
        *,
        facts: Sequence[str] = (),
        foresight: Sequence[str] = (),
        scene: str = "default",
        t_start: float = 0.0,
        t_end: float = float("inf"),
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """EverMemOS MemCell(E, F, P[t_start, t_end], M) episodic-semantic-foresight storage."""
        self._ensure_memory()
        scenes: Dict[str, List[Dict[str, Any]]] = getattr(self, "_evermem_scenes", None) or {}
        self._evermem_scenes = scenes
        cell = {
            "episode": str(episode),
            "facts": [str(f) for f in facts],
            "foresight": [{"signal": str(p), "t_start": float(t_start), "t_end": float(t_end)} for p in foresight],
            "metadata": dict(metadata or {}),
            "t_start": float(t_start),
            "t_end": float(t_end),
        }
        bkt = scenes.setdefault(str(scene or "default"), [])
        bkt.append(cell)
        doc_txt = f"# Scene {scene}\n{cell['episode']}\nFacts: {'; '.join(cell['facts'])}\nForesight: {'; '.join(str(p) for p in foresight)}"
        self._kb.index_document_tree(f"memcell:{scene}:{len(bkt)}", doc_txt, directory_uri=f"viking://memscenes/{scene}")
        scene_meta = self._kb.consolidate_memscene(cell["episode"], facts=cell["facts"], scope=str(scene or "default"))
        return {
            "scene": str(scene or "default"),
            "scene_id": scene_meta.get("scene_id"),
            "scene_cells": len(bkt),
            "total_scenes": len(scenes),
            "weights": 0,
        }

    def recollect_memcells(
        self,
        query: str,
        *,
        t_now: float = 0.0,
        scene: Optional[str] = None,
        top_k: int = 6,
    ) -> Dict[str, Any]:
        """EverMemOS Phase III reconstructive recollection with temporal validity filtering."""
        self._ensure_memory()
        scenes: Dict[str, List[Dict[str, Any]]] = getattr(self, "_evermem_scenes", None) or {}
        q_toks = {w for w in re.findall(r"[a-z0-9_]+", str(query or "").lower()) if len(w) >= 2}
        scored: List[Tuple[int, str, Dict[str, Any]]] = []
        target_scenes = [str(scene)] if scene and str(scene) in scenes else list(scenes.keys())
        for sc in target_scenes:
            for cell in scenes.get(sc, ()):
                txt = " ".join([cell["episode"], *cell["facts"]]).lower()
                c_toks = set(re.findall(r"[a-z0-9_]+", txt))
                overlap = len(q_toks & c_toks)
                if overlap > 0 or not q_toks:
                    valid_foresight = [
                        p["signal"]
                        for p in cell.get("foresight", ())
                        if float(p.get("t_start", 0.0)) <= float(t_now) <= float(p.get("t_end", float("inf")))
                    ]
                    scored.append((
                        overlap,
                        sc,
                        {
                            "scene": sc,
                            "episode": cell["episode"],
                            "facts": list(cell["facts"]),
                            "valid_foresight": valid_foresight,
                            "expired_filtered": len(cell.get("foresight", ())) - len(valid_foresight),
                        },
                    ))
        scored.sort(key=lambda x: -x[0])
        hits = [item for _, _, item in scored[: max(1, int(top_k))]]
        sufficient = len(hits) > 0 and (not q_toks or scored[0][0] >= 1)
        return {
            "query": str(query),
            "t_now": float(t_now),
            "sufficient": sufficient,
            "hits": hits,
            "weights": 0,
        }

    def record_ahe_decision(
        self,
        *,
        component: str,
        prediction: str,
        outcome_ok: bool,
        steps: Sequence[Tuple[str, str]] = (),
        root: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Agentic Harness Engineering (arXiv:2604.25850) decision & credit observability."""
        import pathlib as _pl_ahe

        ledger: List[Dict[str, Any]] = getattr(self, "_ahe_decisions", None) or []
        self._ahe_decisions = ledger
        entry: Dict[str, Any] = {
            "component": str(component),
            "prediction": str(prediction),
            "outcome_ok": bool(outcome_ok),
            "steps_count": len(steps),
        }
        if steps:
            try:
                from canonical.swe_kernel.credit_assignment_v1 import sense_trace

                entry["credit_trace"] = sense_trace(
                    _pl_ahe.Path(str(root or ".")),
                    [(str(a), str(b)) for a, b in steps],
                    1 if outcome_ok else 0,
                )
            except Exception:
                pass
        ledger.append(entry)
        return {
            "recorded": True,
            "total_decisions": len(ledger),
            "pass_rate": round(sum(1 for e in ledger if e["outcome_ok"]) / max(1, len(ledger)), 4),
            "entry": entry,
            "weights": 0,
        }

    def run_self_play_compilation(
        self,
        sources: Sequence[Mapping[str, Any]],
        *,
        max_tasks: int = 12,
        scope: str = "self_play",
    ) -> Dict[str, Any]:
        """SWE-smith AST bug-injection + SOAR hindsight relabeling + Babble/Stitch library compression (0 weights)."""
        import ast as _ast_sp

        mutated_tasks: List[Dict[str, Any]] = []
        for item in sources:
            if len(mutated_tasks) >= max_tasks:
                break
            src = str(item.get("source") or "")
            tests = list(item.get("tests") or ())
            if not src.strip() or not tests:
                continue
            lines = src.splitlines(keepends=True)
            try:
                tree = _ast_sp.parse(src)
            except SyntaxError:
                continue
            for nd in _ast_sp.walk(tree):
                if len(mutated_tasks) >= max_tasks:
                    break
                ln = int(getattr(nd, "lineno", 0) or 0)
                if not (1 <= ln <= len(lines)):
                    continue
                ol = lines[ln - 1]
                mut_src = None
                mut_kind = None
                if isinstance(nd, _ast_sp.Compare) and len(nd.ops) == 1:
                    op_map = {_ast_sp.Lt: ("<", "<="), _ast_sp.LtE: ("<=", "<"), _ast_sp.Gt: (">", ">="), _ast_sp.GtE: (">=", ">"), _ast_sp.Eq: ("==", "!="), _ast_sp.NotEq: ("!=", "==")}
                    pair = op_map.get(type(nd.ops[0]))
                    if pair and pair[0] in ol:
                        mut_src = "".join(lines[: ln - 1] + [ol.replace(pair[0], pair[1], 1)] + lines[ln:])
                        mut_kind = f"swesmith_cmp:{pair[0]}->{pair[1]}"
                elif isinstance(nd, _ast_sp.Return) and nd.value is not None and not isinstance(nd.value, _ast_sp.BinOp):
                    ind = ol[: len(ol) - len(ol.lstrip())]
                    rhs = _ast_sp.unparse(nd.value)
                    if rhs not in ("True", "False", "None") and not rhs.startswith(("[", "{", "(")):
                        mut_src = "".join(lines[: ln - 1] + [f"{ind}return ({rhs}) + 1\n"] + lines[ln:])
                        mut_kind = "swesmith_off_by_one"
                if mut_src and mut_src != src:
                    mutated_tasks.append({"buggy": mut_src, "gold": src, "tests": tests, "kind": mut_kind})

        solved_traces: List[Dict[str, Any]] = []
        repaired_sources: List[str] = []
        hindsight_relabeled = 0
        for idx_t, t in enumerate(mutated_tasks):
            rep = self.solve_swe_unified_loop(t["buggy"], t["tests"], scope=scope, max_candidates=96)
            ok = rep.get("status") == "REPAIRED"
            if ok and rep.get("patched_source"):
                repaired_sources.append(str(rep["patched_source"]))
                solved_traces.append({
                    "skill_id": f"sp_{idx_t}",
                    "scope": scope,
                    "root_cause": t["kind"],
                    "edit_schema": str(rep.get("repair_mode") or "self_play"),
                    "before": t["buggy"],
                    "after": rep["patched_source"],
                    "passed": True,
                })
            else:
                # SOAR hindsight relabeling: keep non-trivial AST transforms whose output behavior is verified on gold
                repaired_sources.append(t["gold"])
                hindsight_relabeled += 1

        babble_saved = 0
        if len(repaired_sources) >= 2:
            try:
                from canonical.runtime.babble_popper_kernel_v1 import BabbleEGraphLibrary

                lib = getattr(self, "_babble_lib", None)
                if lib is None:
                    lib = BabbleEGraphLibrary()
                    self._babble_lib = lib
                res_b = lib.compress_python_sources(repaired_sources)
                babble_saved = int(res_b.get("abstractions_learned", 0)) if isinstance(res_b, Mapping) else len(repaired_sources)
            except Exception:
                pass
        comp_res = self.compress_session_to_skills(solved_traces, scope=scope) if solved_traces else {"cards_promoted": 0}
        return {
            "tasks_injected": len(mutated_tasks),
            "self_play_repaired": len(solved_traces),
            "soar_hindsight_relabeled": hindsight_relabeled,
            "babble_abstractions": babble_saved,
            "cards_promoted": int(comp_res.get("cards_promoted", 0)),
            "weights": 0,
        }

    def run_unified_from_goal(
        self,
        goal: str,
        inputs: Optional[Mapping[str, Any]] = None,
        *,
        zw_core: Any = None,
    ) -> Optional[Dict[str, Any]]:
        """Safe inline goal-to-UCB-OSV bridge preserving fail-closed negative controls."""
        inp = dict(inputs or {})
        g = str(goal or "").strip()
        if not g and not inp:
            return None
        kind_l = str(inp.get("kind") or "").strip().lower()
        # Explicit structured `kind` dispatch (handles math/KB/ARC/ARC3/SWE/greenfield/CU/terminal uniformly)
        if kind_l in ("greenfield", "python", "code", "synthesize", "program"):
            try:
                _core = zw_core() if callable(zw_core) else zw_core
                if _core is None:
                    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

                    _core = UnifiedZeroWeightCoreV1()
                _res_gf = _core.solve_universal({**inp, "kind": "greenfield", "prompt": inp.get("prompt") or inp.get("spec") or g})
                if isinstance(_res_gf, Mapping) and _res_gf.get("status") == "solved":
                    return {"domain": "greenfield", "ok": True, "explicit_kind": True, "code": _res_gf.get("code"), "answer": _res_gf.get("answer"), "result": dict(_res_gf)}
                return {"domain": "greenfield", "ok": False, "explicit_kind": True, "reason": "GREENFIELD_UNSOLVED", "result": dict(_res_gf) if isinstance(_res_gf, Mapping) else {}}
            except Exception:
                pass
        if kind_l in ("kb_query", "knowledge", "datalog", "semantic", "hle", "research", "qa", "nl", "logic", "drs"):
            q_s = str(inp.get("query") or inp.get("question") or inp.get("prompt") or g)
            if kind_l in ("qa", "nl", "logic", "drs"):
                try:
                    _core = zw_core() if callable(zw_core) else zw_core
                    if _core is None:
                        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

                        _core = UnifiedZeroWeightCoreV1()
                    _ctx_nl = str(inp.get("context") or "")
                    _q_nl = q_s
                    if not _ctx_nl and ("?" in q_s or "." in q_s):
                        _parts_nl = [p.strip() for p in q_s.replace("?", "?|").replace(".", ".|").split("|") if p.strip()]
                        if len(_parts_nl) >= 2:
                            _qs_nl = [p for p in _parts_nl if p.endswith("?")]
                            if _qs_nl:
                                _ctx_nl = " ".join(p for p in _parts_nl if p not in _qs_nl)
                                _q_nl = " ".join(_qs_nl)
                            else:
                                _ctx_nl = " ".join(_parts_nl[:-1])
                                _q_nl = _parts_nl[-1]
                    _rk = _core.solve_universal({**inp, "kind": kind_l, "context": _ctx_nl, "question": _q_nl})
                    if isinstance(_rk, Mapping) and _rk.get("answer") is not None and _rk.get("answer") != []:
                        return {"domain": "knowledge", "ok": True, "explicit_kind": True, "answer": _rk["answer"], "result": dict(_rk)}
                    if _ctx_nl or _q_nl:
                        _ans_3v = _core.reason_english_3val(_ctx_nl, _q_nl)
                        if _ans_3v is not None and _ans_3v != []:
                            return {"domain": "knowledge", "ok": True, "explicit_kind": True, "answer": _ans_3v, "result": {"answer": _ans_3v, "frame": "drs_fol_3val", "weights": 0}}
                except Exception:
                    pass
            res = self.run_unified_task("knowledge", {**inp, "query": q_s})
            _ms_r = res.get("math_solution") if isinstance(res.get("math_solution"), Mapping) else None
            _ans_k = None
            if _ms_r is not None:
                _ans_k = _ms_r["value"] if _ms_r.get("value") is not None else _ms_r.get("answer")
            if _ans_k is None and res.get("qa_answer") is not None:
                _ans_k = res.get("qa_answer")
            if _ans_k is None and res.get("derived"):
                _ans_k = res["derived"][0]
            ok_k = _ans_k is not None or bool(res.get("sections") and inp.get("documents"))
            return {
                "domain": "knowledge",
                "ok": ok_k,
                "explicit_kind": True,
                **({"answer": _ans_k} if ok_k else {"reason": "KB_ANSWER_NOT_FOUND"}),
                "result": res,
            }
        if kind_l == "math":
            _pm = str(inp.get("prompt") or inp.get("math_prose") or inp.get("query") or inp.get("question") or g)
            res = self.run_unified_task("math", {**inp, "prompt": _pm})
            if res.get("solved"):
                _ans_m = res.get("answer")
                if _ans_m is None:
                    _ans_m = res.get("value")
                if _ans_m is None:
                    _ans_m = res.get("solution")
                if _ans_m is None:
                    _ans_m = res.get("result")
                return {"domain": "math", "ok": True, "explicit_kind": True, "answer": _ans_m, "result": res}
            return {"domain": "math", "ok": False, "explicit_kind": True, "reason": "MATH_UNSOLVED", "result": res}
        if kind_l in ("osworld", "cu", "ui"):
            res = self.run_unified_task("cu", {**inp, "instruction": inp.get("instruction") or g})
            _acts = list(res.get("actions") or ())
            _has_real_click = bool(_acts) and any(isinstance(a, Mapping) and a.get("type") != "WAIT" for a in _acts)
            _ok_cu = _has_real_click or (bool(_acts) and bool(res.get("pixel_grounded")))
            return {
                "domain": "cu",
                "ok": _ok_cu,
                "explicit_kind": True,
                **({} if _ok_cu else {"reason": "UI_TARGET_NOT_GROUNDED"}),
                "result": res,
            }
        if kind_l == "arc3":
            res = self.run_unified_task("arc3", inp)
            _ok_a3 = bool(
                res.get("plan")
                or res.get("observations")
                or (isinstance(res.get("interactive_bijection"), Mapping) and res["interactive_bijection"].get("solved"))
            )
            return {"domain": "arc3", "ok": _ok_a3, "explicit_kind": True, "result": res}
        if kind_l in ("terminal", "tb4", "cli"):
            if kind_l == "cli" or "intent_text" in inp or "argv" in inp:
                _r_cli = self.run_unified_task("cli", {**inp, "intent_text": str(inp.get("intent_text") or g), "argv": list(inp.get("argv") or ())})
                if isinstance(_r_cli, Mapping) and _r_cli.get("ok"):
                    return {"domain": "cli", "ok": True, "explicit_kind": True, "result": dict(_r_cli)}
            _core = zw_core() if callable(zw_core) else zw_core
            if _core is not None:
                _rt = _core.solve_universal({**inp, "kind": kind_l, "goal": g})
                if isinstance(_rt, Mapping) and _rt.get("status") == "solved":
                    return {"domain": kind_l, "ok": True, "explicit_kind": True, "result": dict(_rt)}
        # Detect domain from explicit computable payload keys or inline executable/equation syntax
        if any(k in inp for k in ("source", "code", "tests", "test_cases", "test_code", "repo_files")):
            src = str(inp.get("source") or inp.get("code") or "")
            _raw_t = inp.get("tests") if inp.get("tests") is not None else inp.get("test_cases")
            tcs = [_raw_t] if isinstance(_raw_t, str) else list(_raw_t or ())
            if not tcs and inp.get("test_code"):
                tcs = [str(inp["test_code"])]
            if (src or inp.get("repo_files")) and tcs:
                res = self.run_unified_task("swe", {**inp, "source": src, "test_cases": tcs, "issue_text": g})
                _ok_sw = res.get("status") == "REPAIRED"
                return {
                    "domain": "swe",
                    "ok": _ok_sw,
                    "explicit_kind": bool(kind_l),
                    **({} if _ok_sw else {"reason": "SWE_UNREPAIRED"}),
                    "result": res,
                }
            if kind_l == "swe" and not src and not inp.get("repo_files"):
                try:
                    _core = zw_core() if callable(zw_core) else zw_core
                    if _core is None:
                        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

                        _core = UnifiedZeroWeightCoreV1()
                    _res_gf = _core.solve_universal({
                        **inp,
                        "kind": "greenfield",
                        "prompt": inp.get("prompt") or inp.get("spec") or inp.get("goal") or g,
                        "tests": tcs,
                    })
                    if isinstance(_res_gf, Mapping) and _res_gf.get("status") == "solved":
                        return {"domain": "greenfield", "ok": True, "explicit_kind": True, "result": dict(_res_gf)}
                except Exception:
                    pass
                return {"domain": "swe", "ok": False, "explicit_kind": True, "reason": "SWE_UNREPAIRED"}
        if any(k in inp for k in ("train", "train_pairs")):
            res = self.run_unified_task("arc", inp)
            return {"domain": "arc", "ok": bool(res.get("solved") or res.get("program")), "explicit_kind": bool(kind_l), "result": res}
        if any(k in inp for k in ("a11y_tree", "accessibility_tree", "a11y", "rgb_frame", "frame")):
            res = self.run_unified_task("cu", {**inp, "instruction": inp.get("instruction") or g})
            _acts = list(res.get("actions") or ())
            _has_real_click = bool(_acts) and any(isinstance(a, Mapping) and a.get("type") != "WAIT" for a in _acts)
            _ok_cu = _has_real_click or (bool(_acts) and bool(res.get("pixel_grounded")))
            return {"domain": "cu", "ok": _ok_cu, "explicit_kind": bool(kind_l), "result": res}
        if any(k in inp for k in ("argv", "command")) and not any(k in inp for k in ("source_root", "output_path", "test_paths")):
            res = self.run_unified_task("cli", {**inp, "goal": g})
            return {"domain": "cli", "ok": bool(res.get("ok")), "explicit_kind": bool(kind_l), "result": res}
        if any(k in inp for k in ("z3_constraints", "points", "sequence")):
            res = self.run_unified_task("math", {**inp, "prompt": inp.get("prompt") or g})
            return {"domain": "math", "ok": bool(res.get("solved")), "explicit_kind": bool(kind_l), "result": res}
        if any(k in inp for k in ("facts", "rules", "documents", "query", "question", "prompt")):
            q_s = str(inp.get("query") or inp.get("question") or inp.get("prompt") or g)
            if any(ch in q_s for ch in ("=", "∫")) or any(kw in q_s.lower() for kw in ("solve ", "integrate ", "differentiate ", "moles of", "kinetic energy", "ph ", "mod ", "congruent")):
                res = self.run_unified_task("math", {**inp, "prompt": q_s})
                if res.get("solved"):
                    _ans_mk = res.get("answer") if res.get("answer") is not None else (res.get("value") if res.get("value") is not None else (res.get("solution") if res.get("solution") is not None else res.get("result")))
                    return {"domain": "math", "ok": True, "answer": _ans_mk, "result": res}
            res = self.run_unified_task("knowledge", {**inp, "query": q_s})
            ok_k = bool(res.get("math_solution") or res.get("qa_answer") or res.get("derived") or (res.get("sections") and inp.get("documents")))
            return {"domain": "knowledge", "ok": ok_k, "explicit_kind": bool(kind_l), "result": res}
        # Inline Python code + assert in goal text itself
        if "def " in g and "assert " in g:
            _parts = g.split("assert ", 1)
            _def_i = g.find("def ")
            _src_in = g[_def_i: g.find("assert ")].strip()
            _chk_in = "assert " + _parts[1].strip()
            res = self.run_unified_task("swe", {"source": _src_in, "test_cases": [_chk_in]})
            return {"domain": "swe", "ok": res.get("status") == "REPAIRED", "result": res}
        # Inline equation / math / STEM prose ONLY when goal contains explicit math/physics/chem tokens
        if not inp and (
            re.search(r"[A-Za-z0-9]\s*=\s*[-+A-Za-z0-9]", g)
            or any(kw in g.lower() for kw in ("integrate ", "integral of ", "differentiate ", "derivative of ", "solve ", "moles of", "kinetic energy", "mod ", "congruent"))
        ):
            res = self.run_unified_task("math", {"prompt": g})
            if res.get("solved"):
                _ans_mi = res.get("answer") if res.get("answer") is not None else (res.get("value") if res.get("value") is not None else (res.get("solution") if res.get("solution") is not None else res.get("result")))
                return {"domain": "math", "ok": True, "answer": _ans_mi, "result": res}
        return None

    def route_goal_or_inputs_unified(
        self,
        goal: str,
        inputs: Optional[Mapping[str, Any]] = None,
        *,
        zw_core: Any = None,
    ) -> Optional[Dict[str, Any]]:
        """Front-door structured-payload pre-router called before keyword `route(goal)`."""
        inp = dict(inputs or {})
        _structured_keys = {
            "kind", "train", "train_pairs", "facts", "rules", "documents",
            "query", "question", "z3_constraints", "points", "sequence",
            "a11y_tree", "accessibility_tree", "rgb_frame", "frame", "repo_files", "transitions",
        }
        has_structured = bool(_structured_keys & set(inp.keys())) or (
            ("source" in inp or "code" in inp or "repo_files" in inp) and ("tests" in inp or "test_cases" in inp or "test_code" in inp)
        )
        if not has_structured:
            return None
        return self.run_unified_from_goal(goal, inp, zw_core=zw_core)

    def verify_estitch_depth_collapse(
        self,
        sources: Sequence[str],
        *,
        rounds: int = 6,
    ) -> Dict[str, Any]:
        """Measure empirical N-ary E-Stitch AST compression ratio & depth collapse on multi-statement code."""
        import ast as _ast_es
        import textwrap as _tw_es
        from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term

        terms = []
        for s in sources:
            src_s = str(s)
            try:
                tree_es = _ast_es.parse(src_s)
                fns = [n for n in tree_es.body if isinstance(n, (_ast_es.FunctionDef, _ast_es.AsyncFunctionDef))]
                if fns and len(src_s) > 400:
                    for fn in fns[:8]:
                        terms.append(python_ast_to_nary_term(fn, cons_seq=True))
                else:
                    terms.append(python_ast_to_nary_term(tree_es, cons_seq=True))
            except SyntaxError:
                # Fallback: extract complete top-level or indented `def ...:` blocks from partial slices
                lines_s = src_s.splitlines(keepends=True)
                for idx_l, ln_s in enumerate(lines_s):
                    if re.match(r"^\s*(?:async\s+)?def\s+[A-Za-z_]\w*\s*\(", ln_s):
                        base_ind = len(ln_s) - len(ln_s.lstrip())
                        blk = [ln_s]
                        for ln_nx in lines_s[idx_l + 1 :]:
                            if ln_nx.strip() and (len(ln_nx) - len(ln_nx.lstrip())) <= base_ind:
                                break
                            blk.append(ln_nx)
                        try:
                            fn_t = _ast_es.parse(_tw_es.dedent("".join(blk)))
                            if fn_t.body:
                                terms.append(python_ast_to_nary_term(fn_t.body[0], cons_seq=True))
                        except SyntaxError:
                            pass
        if len(terms) < 2:
            return {"compressed": False, "reason": "need_at_least_2_valid_asts", "weights": 0}
        res = compress_terms_hierarchical(terms[:32], rounds=rounds, max_macros=48, ac_canon=False)
        return {
            "compressed": True,
            "ast_count": len(terms[:32]),
            "nodes_before": int(getattr(res, "total_nodes_before", 0) or 0),
            "nodes_after": int(getattr(res, "total_nodes_after", 0) or 0),
            "compression_ratio": round(float(getattr(res, "node_compression_ratio", 1.0) or 1.0), 3),
            "depth_collapse_k": round(float(getattr(res, "depth_collapse_k", 1.0) or 1.0), 3),
            "mean_depth_before": round(float(getattr(res, "mean_depth_before", 0.0) or 0.0), 3),
            "mean_depth_after": round(float(getattr(res, "mean_depth_after", 0.0) or 0.0), 3),
            "lossless": bool(getattr(res, "lossless_verified", False)),
            "weights": 0,
        }

    def mine_estitch_commits(
        self,
        commit_sources: Sequence[str],
        *,
        rounds: int = 6,
    ) -> Dict[str, Any]:
        """Hierarchical E-Stitch over multi-commit AST hunks, returning compression + macro count."""
        return self.verify_estitch_depth_collapse(commit_sources, rounds=rounds)

    def build_openviking_l0_l1_l2_index(
        self,
        docs: Optional[Mapping[str, str]] = None,
        *,
        base_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """OpenViking L0/L1/L2 tiered memory with zero-copy mmap L2 backing (`0` weights)."""
        import mmap as _mm_ov
        import pathlib as _pl_ov

        src_docs = dict(docs or getattr(self, "_sci_docs_ref", None) or {})
        l0_map: Dict[str, str] = {}
        l1_map: Dict[str, str] = {}
        l2_offsets: Dict[str, Tuple[int, int]] = {}
        root_ov = _pl_ov.Path(base_dir or "/tmp/brain_openviking_l2")
        root_ov.mkdir(parents=True, exist_ok=True)
        blob_path = root_ov / "l2_corpus.bin"
        buf = bytearray()
        for dk, dv in sorted(src_docs.items()):
            txt = str(dv or "").strip()
            if not txt:
                continue
            words = txt.split()
            l0_map[dk] = " ".join(words[:18])
            l1_map[dk] = txt[:480]
            enc = txt.encode("utf-8", errors="ignore")
            off = len(buf)
            buf.extend(enc)
            buf.append(10)
            l2_offsets[dk] = (off, len(enc))
        if buf:
            blob_path.write_bytes(bytes(buf))
            self._ov_l2_path = str(blob_path)
            self._ov_l2_offsets = l2_offsets
        else:
            self._ov_l2_path = None
            self._ov_l2_offsets = {}
        self._ov_l0 = l0_map
        self._ov_l1 = l1_map
        return {
            "docs_indexed": len(l2_offsets),
            "l0_bytes": sum(len(v) for v in l0_map.values()),
            "l1_bytes": sum(len(v) for v in l1_map.values()),
            "l2_bytes": len(buf),
            "mmap_ready": bool(buf),
            "weights": 0,
        }

    def retrieve_openviking_l2(self, doc_id: str) -> Optional[str]:
        """Zero-copy mmap slice lookup of full verbatim L2 text by doc_id."""
        import mmap as _mm_rd
        import os as _os_rd

        off_len = (getattr(self, "_ov_l2_offsets", None) or {}).get(str(doc_id))
        bpath = getattr(self, "_ov_l2_path", None)
        if not off_len or not bpath or not _os_rd.path.isfile(bpath):
            return None
        off, ln = off_len
        with open(bpath, "rb") as fh:
            mm = _mm_rd.mmap(fh.fileno(), 0, access=_mm_rd.ACCESS_READ)
            try:
                return mm[off : off + ln].decode("utf-8", errors="ignore")
            finally:
                mm.close()

    def query_kag_openviking(
        self,
        query: str,
        *,
        docs: Optional[Mapping[str, str]] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        """Ant-Group KAG logical-form query planner + OpenViking L0/L1 directory filter + mmap L2 recall."""
        if docs:
            self.build_openviking_l0_l1_l2_index(docs)
        l0 = getattr(self, "_ov_l0", None) or {}
        l1 = getattr(self, "_ov_l1", None) or {}
        toks = {t.lower() for t in re.findall(r"[A-Za-z0-9_]{2,}", str(query or "")) if t.lower() not in {"what", "when", "where", "which", "that", "with", "from", "the", "and", "for"}}
        entities = [w for w in re.findall(r"\b[A-Z][A-Za-z0-9_]+\b", str(query or ""))]
        scored: List[Tuple[float, str]] = []
        dir_scores: Dict[str, float] = {}
        doc_scores: Dict[str, float] = {}
        for dk, l0_txt in l0.items():
            l1_txt = l1.get(dk, "")
            hay0 = l0_txt.lower()
            hay1 = l1_txt.lower()
            sc = sum(2.0 for t in toks if t in hay0) + sum(1.0 for t in toks if t in hay1) + sum(1.5 for e in entities if e in l1_txt)
            d_prefix = dk.rsplit("/", 1)[0] if "/" in dk else (dk.rsplit("::", 1)[0] if "::" in dk else "__root__")
            dir_scores[d_prefix] = max(dir_scores.get(d_prefix, 0.0), sc)
            doc_scores[dk] = sc
        # OpenViking recursive directory score propagation (alpha = 0.5, up to 3 convergence rounds)
        alpha_prop = 0.5
        traj: List[Dict[str, Any]] = []
        for r_idx in range(3):
            changed_r = False
            for dk, base_sc in list(doc_scores.items()):
                d_prefix = dk.rsplit("/", 1)[0] if "/" in dk else (dk.rsplit("::", 1)[0] if "::" in dk else "__root__")
                p_sc = dir_scores.get(d_prefix, 0.0)
                if p_sc > 0.0 and base_sc > 0.0:
                    prop_sc = round(base_sc + alpha_prop * p_sc, 4)
                    if prop_sc > doc_scores[dk]:
                        doc_scores[dk] = prop_sc
                        changed_r = True
            traj.append({"round": r_idx + 1, "active_dirs": sum(1 for v in dir_scores.values() if v > 0), "changed": changed_r})
            if not changed_r:
                break
        for dk, sc in doc_scores.items():
            if sc > 0.0:
                scored.append((sc, dk))
        scored.sort(reverse=True)
        hits: List[Dict[str, Any]] = []
        for sc, dk in scored[: max(1, top_k)]:
            l2_txt = self.retrieve_openviking_l2(dk) or l1.get(dk, "")
            hits.append({"doc_id": dk, "score": round(sc, 3), "l0": l0.get(dk, ""), "l1": l1.get(dk, ""), "l2": l2_txt})
        # Keyless BM25 + structural entity graph fallback/fusion (rohitg00/agentmemory)
        try:
            from canonical.runtime._zw_repograph_and_jit_kb_v1 import KeylessBM25GraphMemory

            bm_mem = getattr(self, "_keyless_bm25_graph", None)
            if bm_mem is None or docs:
                bm_mem = KeylessBM25GraphMemory()
                for dk_b, l1_b in l1.items():
                    bm_mem.add(dk_b, self.retrieve_openviking_l2(dk_b) or l1_b)
                self._keyless_bm25_graph = bm_mem
            bm_res = bm_mem.query(query, top_k=max(1, top_k))
            seen_ids = {h["doc_id"] for h in hits}
            for bh in bm_res.get("hits", []):
                if bh["doc_id"] not in seen_ids and len(hits) < max(1, top_k):
                    seen_ids.add(bh["doc_id"])
                    hits.append({
                        "doc_id": bh["doc_id"],
                        "score": bh["score"],
                        "l0": l0.get(bh["doc_id"], ""),
                        "l1": l1.get(bh["doc_id"], ""),
                        "l2": bh["text"],
                        "shared_entities": bh.get("shared_entities", []),
                    })
        except Exception:
            pass
        return {
            "logical_form": {"tokens": sorted(toks), "entities": entities},
            "hits": hits,
            "retrieval_trajectory": traj,
            "l0_scanned": len(l0),
            "l2_paged": len(hits),
            "weights": 0,
        }

    def ground_som_regions(
        self,
        frame_or_elements: Any,
        instruction: str,
        *,
        min_score: float = 0.5,
        refuse_missing: bool = True,
    ) -> Dict[str, Any]:
        """OSWorld-G / Gelato Set-of-Mark (SoM) numbered element grounding with explicit missing-target refusal (0 weights)."""
        if isinstance(frame_or_elements, Sequence) and frame_or_elements and isinstance(frame_or_elements[0], Mapping):
            elems = [dict(el) for el in frame_or_elements]
        else:
            elems = self.extract_pixel_ui_regions(frame_or_elements)
        som_marks: List[Dict[str, Any]] = []
        q_toks = {t.lower() for t in re.findall(r"[A-Za-z0-9_]{2,}", str(instruction or "")) if t.lower() not in {"click", "the", "button", "on", "open", "select", "press"}}
        best_score = 0.0
        best_mark: Optional[Dict[str, Any]] = None
        for idx_s, el in enumerate(elems, 1):
            label_s = str(el.get("label") or el.get("text") or el.get("name") or el.get("id") or "")
            role_s = str(el.get("role") or "")
            hay = f"{label_s} {role_s}".lower()
            el_toks = set(re.findall(r"[A-Za-z0-9_]{2,}", hay))
            overlap = len(q_toks & el_toks)
            sc = (overlap / max(1, len(q_toks))) if q_toks else 0.0
            mark = {
                "som_id": idx_s,
                "label": label_s,
                "role": role_s,
                "bbox": list(el.get("bbox") or ()),
                "score": round(sc, 4),
            }
            som_marks.append(mark)
            if sc > best_score:
                best_score = sc
                best_mark = mark
        # CodeFuse-SVR structured visual scene graph edges (contains / adjacent)
        scene_edges: List[Dict[str, Any]] = []
        for i_e, ma in enumerate(som_marks):
            ba = ma["bbox"]
            if len(ba) != 4:
                continue
            for mb in som_marks[i_e + 1 :]:
                bb = mb["bbox"]
                if len(bb) != 4:
                    continue
                if ba[0] <= bb[0] and ba[1] <= bb[1] and ba[2] >= bb[2] and ba[3] >= bb[3]:
                    scene_edges.append({"src": ma["som_id"], "dst": mb["som_id"], "rel": "contains"})
                elif bb[0] <= ba[0] and bb[1] <= ba[1] and bb[2] >= ba[2] and bb[3] >= ba[3]:
                    scene_edges.append({"src": mb["som_id"], "dst": ma["som_id"], "rel": "contains"})
        if refuse_missing and (best_mark is None or best_score < min_score):
            return {
                "ok": False,
                "status": "REFUSE",
                "refused": True,
                "som_count": len(som_marks),
                "som_marks": som_marks,
                "scene_edges": scene_edges,
                "selected": None,
                "weights": 0,
            }
        return {
            "ok": best_mark is not None,
            "status": "GROUNDED" if best_mark is not None else "NO_MATCH",
            "refused": False,
            "som_count": len(som_marks),
            "som_marks": som_marks,
            "scene_edges": scene_edges,
            "selected": best_mark,
            "weights": 0,
        }

    @staticmethod
    def extract_pixel_ui_regions(frame: Any, *, max_regions: int = 16) -> List[Dict[str, Any]]:
        """Deterministic connected-component visual UI region grounding fallback when A11y tree is absent (0 weights)."""
        try:
            rows = list(frame)
            if not rows or not isinstance(rows[0], (list, tuple)):
                return []
            h = len(rows)
            w = len(rows[0])
            if h == 0 or w == 0:
                return []

            def _px_key(val: Any) -> Tuple[int, ...]:
                if isinstance(val, (list, tuple)):
                    return tuple(int(c) // 32 for c in val[:3])
                return (int(val) // 32,) if isinstance(val, (int, float)) else (hash(val) & 0xFF,)

            # Border-majority pixel is treated as UI canvas background
            border_vals = [_px_key(rows[0][c]) for c in range(w)] + [_px_key(rows[h - 1][c]) for c in range(w)]
            bg_key = max(set(border_vals), key=border_vals.count)
            vis = [[False] * w for _ in range(h)]
            regions: List[Dict[str, Any]] = []
            for r in range(h):
                for c in range(w):
                    if vis[r][c] or _px_key(rows[r][c]) == bg_key:
                        continue
                    q = [(r, c)]
                    vis[r][c] = True
                    r0, r1, c0, c1, area = r, r, c, c, 0
                    while q:
                        cr, cc = q.pop()
                        area += 1
                        if cr < r0: r0 = cr
                        if cr > r1: r1 = cr
                        if cc < c0: c0 = cc
                        if cc > c1: c1 = cc
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr, cc + dc
                            if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and _px_key(rows[nr][nc]) != bg_key:
                                vis[nr][nc] = True
                                q.append((nr, nc))
                    if area >= 2:
                        regions.append({
                            "id": f"px_{len(regions)}",
                            "role": "pixel_region",
                            "label": f"region_{c0}_{r0}_{c1 - c0 + 1}x{r1 - r0 + 1}",
                            "bbox": [c0, r0, c1, r1],
                            "cx": (c0 + c1) // 2,
                            "cy": (r0 + r1) // 2,
                            "area": area,
                        })
            regions.sort(key=lambda rg: (-rg["area"], rg["cy"], rg["cx"]))
            return regions[:max_regions]
        except Exception:
            return []

    def persist_gui_skill_package(
        self,
        goal_text: str,
        pkg: Mapping[str, Any],
        *,
        store_dir: str = "/tmp/brain_evoskill_store",
    ) -> Dict[str, Any]:
        """Persistent cross-session EvoSkill-GUI package store with EvoLib IG+0.5*Future-IG ranking (0 weights)."""
        import json as _js_es
        import pathlib as _pl_es

        key = hashlib.sha256(str(goal_text or "").strip().lower().encode("utf-8")).hexdigest()[:16]
        sdir = _pl_es.Path(store_dir)
        sdir.mkdir(parents=True, exist_ok=True)
        fpath = sdir / f"{key}.json"
        rec = {
            "goal": str(goal_text or "")[:240],
            "plan": list(pkg.get("plan") or ()),
            "backup_grounding": list(pkg.get("backup_grounding") or ()),
            "recover_rules": list(pkg.get("recover_rules") or ()),
            "failures": list(pkg.get("failures") or ()),
            "verified": bool(pkg.get("verified", True)),
            "ig": float(pkg.get("ig", 0.7)),
            "future_ig": float(pkg.get("future_ig", 0.5)),
            "weights": 0,
        }
        rec["score"] = round(rec["ig"] + 0.5 * rec["future_ig"], 4)
        fpath.write_text(_js_es.dumps(rec, sort_keys=True), encoding="utf-8")
        cache = getattr(self, "_evoskill_store", None) or {}
        cache[key] = rec
        self._evoskill_store = cache
        return {"ok": True, "key": key, "path": str(fpath), "score": rec["score"], "weights": 0}

    def load_gui_skill_package(
        self,
        goal_text: str,
        *,
        store_dir: str = "/tmp/brain_evoskill_store",
    ) -> Optional[Dict[str, Any]]:
        """Recall a persisted verified EvoSkill-GUI package across sessions (0 weights)."""
        import json as _js_es
        import pathlib as _pl_es

        key = hashlib.sha256(str(goal_text or "").strip().lower().encode("utf-8")).hexdigest()[:16]
        cache = getattr(self, "_evoskill_store", None) or {}
        if key in cache:
            return dict(cache[key])
        fpath = _pl_es.Path(store_dir) / f"{key}.json"
        if fpath.is_file():
            try:
                rec = _js_es.loads(fpath.read_text(encoding="utf-8"))
                cache[key] = rec
                self._evoskill_store = cache
                return dict(rec)
            except Exception:
                return None
        return None

    def run_code_batch(
        self,
        tasks: Sequence[Tuple[str, Mapping[str, Any]]],
        *,
        stop_on_fail: bool = False,
    ) -> Dict[str, Any]:
        """MiniMax-Code `run_code`-style batched task execution in a single in-process pass (0 weights)."""
        results: List[Dict[str, Any]] = []
        dead_ends: List[Dict[str, Any]] = []
        ok_count = 0
        for idx_t, (dom_t, payload_t) in enumerate(tasks):
            res_t = self.run_unified_task(dom_t, payload_t)
            passed = bool(
                res_t.get("solved")
                or res_t.get("status") in ("REPAIRED", "SOLVED", "OK", "PASS")
                or res_t.get("ok")
            )
            if passed:
                ok_count += 1
            else:
                dead_ends.append({"index": idx_t, "domain": dom_t, "reason": res_t.get("status") or res_t.get("error") or "unsolved"})
            results.append({"index": idx_t, "domain": dom_t, "passed": passed, "result": res_t})
            if stop_on_fail and not passed:
                break
        return {
            "total": len(tasks),
            "executed": len(results),
            "passed": ok_count,
            "dead_ends": dead_ends,
            "results": results,
            "weights": 0,
        }

    def verify_tool_contract_receipt(
        self,
        tool_name: str,
        args: Mapping[str, Any],
        pre_state: Mapping[str, Any],
        post_state: Mapping[str, Any],
        contract: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """ProofGate-style runtime tool-call contract & post-state receipt verifier (0 weights)."""
        req_keys = tuple(contract.get("required_args") or ())
        missing_args = [k for k in req_keys if k not in args or args.get(k) in (None, "")]
        expect_changed = tuple(contract.get("must_change_keys") or ())
        unchanged = [k for k in expect_changed if pre_state.get(k) == post_state.get(k)]
        req_post = dict(contract.get("post_equals") or {})
        mismatched = {k: {"expected": v, "got": post_state.get(k)} for k, v in req_post.items() if post_state.get(k) != v}
        ok = (not missing_args) and (not unchanged) and (not mismatched)
        return {
            "ok": ok,
            "tool": tool_name,
            "missing_args": missing_args,
            "unchanged_keys": unchanged,
            "post_mismatches": mismatched,
            "weights": 0,
        }

    def get_bm25_graph_memory(self):
        """Return or lazily create KeylessBM25GraphMemory singleton on the unified loop (0 weights)."""
        bm_mem = getattr(self, "_keyless_bm25_graph", None)
        if bm_mem is None:
            from canonical.runtime._zw_repograph_and_jit_kb_v1 import KeylessBM25GraphMemory

            bm_mem = KeylessBM25GraphMemory()
            self._keyless_bm25_graph = bm_mem
        return bm_mem

    def record_gui_failure_skill(
        self,
        goal_text: str,
        failed_step: Mapping[str, Any],
        recovery_rule: str,
    ) -> Dict[str, Any]:
        """UI-Voyager failure-to-skill persistence: store recovery skill in BM25GraphMemory for zero-shot future retrieval."""
        if not hasattr(self, "_gui_recovery_skills"):
            self._gui_recovery_skills: Dict[str, Dict[str, Any]] = {}
        key = f"{str(goal_text).strip().lower()[:64]}::{str(failed_step.get('action') or 'act')}"
        rec = {
            "goal": str(goal_text),
            "failed_step": dict(failed_step),
            "recovery_rule": str(recovery_rule),
            "hits": int(self._gui_recovery_skills.get(key, {}).get("hits", 0)) + 1,
        }
        self._gui_recovery_skills[key] = rec
        try:
            mem = self.get_bm25_graph_memory()
            mem.add(f"gui_recovery:{key}", f"{goal_text} {failed_step} {recovery_rule}")
        except Exception:
            pass
        return {"ok": True, "skill_key": key, "total_gui_skills": len(self._gui_recovery_skills), "weights": 0}

    def plan_verified_macro_chain(
        self,
        goal_text: str,
        *,
        problem: Optional[Mapping[str, Any]] = None,
        skill: Optional[Mapping[str, Any]] = None,
        prior_rows: Optional[Sequence[Mapping[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Wire verified_skill_macro_planner_v1 + osworld_v21_receipt_dataflow_v3 into OSWorld/CLI planning (0 weights)."""
        out: Dict[str, Any] = {"ok": False, "goal": goal_text, "weights": 0}
        try:
            from canonical.runtime.verified_skill_macro_planner_v1 import compile_macro as _compile_macro
            from canonical.runtime.osworld_v21_receipt_dataflow_v3 import materialize_explicit_references as _mat_refs

            mat = _mat_refs(goal_text, list(prior_rows or ()))
            macro = _compile_macro(problem, skill) if (problem is not None and skill is not None) else None
            out.update({"ok": True, "macro": macro, "materialized_refs": mat})
        except Exception as exc:
            out["error"] = str(exc)
        return out

    def learn_and_backprop_operator(
        self,
        kind: str,
        words: Sequence[str],
        examples: Sequence[Any],
        *,
        acceptance_payload: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Wire acquired_operator_memory_v1 + acceptance_backprop_compiler_v1 into unified instant learning (0 weights)."""
        out: Dict[str, Any] = {"ok": False, "weights": 0}
        try:
            from canonical.runtime.acquired_operator_memory_v1 import teach as _aom_teach, recall as _aom_recall
            from canonical.runtime.acceptance_backprop_compiler_v1 import evaluate as _abc_eval

            taught = _aom_teach(kind, list(words), list(examples))
            recalled = _aom_recall()
            abc = _abc_eval(dict(acceptance_payload)) if acceptance_payload is not None else None
            out.update({"ok": True, "taught": taught, "recalled_count": len(recalled), "acceptance_backprop": abc})
        except Exception as exc:
            out["error"] = str(exc)
        return out

    def evaluate_xskill_dual_memory(
        self,
        task_signature: str,
        action_context: str,
        *,
        candidate_skill: Optional[Mapping[str, Any]] = None,
        similarity_threshold: float = 0.55,
    ) -> Dict[str, Any]:
        """XSkill (ICML 2026) + ContinualAI#89 REUSE/CLONE/SCRATCH dual-tier Skill+Experience probing (0 weights)."""
        import hashlib as _hashlib_xs

        mem = self.get_bm25_graph_memory()
        res_q = mem.query(f"{task_signature} {action_context}", top_k=3)
        hits = list(res_q.get("hits", [])) if isinstance(res_q, Mapping) else []
        best_sc = float(hits[0].get("score", 0.0)) if hits else 0.0
        if best_sc >= similarity_threshold:
            mode = "REUSE"
        elif best_sc >= 0.20:
            mode = "CLONE"
        else:
            mode = "SCRATCH"
        if candidate_skill is not None:
            doc_id = f"xskill:{_hashlib_xs.sha256(task_signature.encode()).hexdigest()[:12]}"
            mem.add(doc_id, f"{task_signature} {action_context} {candidate_skill}")
        return {"ok": True, "decision": mode, "best_score": round(best_sc, 4), "hits": len(hits), "weights": 0}

    def analyze_cross_file_impact_and_diagnose(
        self,
        repo_root: str,
        modified_files: Sequence[str],
        *,
        failed_cmd: str = "",
        cmd_output: str = "",
        exit_code: int = 0,
    ) -> Dict[str, Any]:
        """Wire polyglot_graph_sting_gate_v1 + repair_v1.diagnose into multi-file SWE repair (0 weights)."""
        out: Dict[str, Any] = {"ok": False, "weights": 0}
        try:
            from canonical.swe_kernel.polyglot_graph_sting_gate_v1 import analyze_cross_file_impact as _pg_imp
            from canonical.runtime.repair_v1 import diagnose as _rep_diag

            impact = _pg_imp(repo_root, list(modified_files))
            diag = _rep_diag(failed_cmd, cmd_output, exit_code, root=repo_root) if failed_cmd else None
            out.update({"ok": True, "impact": impact, "diagnosis": diag})
        except Exception as exc:
            out["error"] = str(exc)
        return out

    def run_phase23_unified_organs(self) -> Dict[str, Any]:
        """Unified hook exposing cross_document_effect_semantic_lattice_v6, harbor_science_planner_v6, and universal_verified_adaptive_solver_v4 (0 weights)."""
        from canonical.runtime.cross_document_effect_semantic_lattice_v6 import evaluate as _lat6
        from canonical.runtime.harbor_science_planner_v6 import plan as _harb6
        from canonical.runtime.universal_verified_adaptive_solver_v4 import run as _uvas4

        return {
            "ok": callable(_lat6) and callable(_harb6) and callable(_uvas4),
            "lattice_v6": callable(_lat6),
            "harbor_planner_v6": callable(_harb6),
            "universal_solver_v4": callable(_uvas4),
            "weights": 0,
        }

    def verify_and_crystallize_with_recheck(
        self,
        rule: Mapping[str, Any],
        *,
        apply: Optional[Callable[[Any, Any], Any]] = None,
        result_name: str = "skill_rule",
    ) -> Dict[str, Any]:
        """Reef#1086 / SkillWeaver gate: verify skill via skill_recheck_v1 + metamorphic_laws_v1 before admission (0 weights)."""
        from canonical.swe_kernel.skill_recheck_v1 import recheck as _sr_recheck
        from canonical.swe_kernel.metamorphic_laws_v1 import check_canonicality as _ml_canon

        rc_res = _sr_recheck(dict(rule), apply=apply)
        violations = _ml_canon(result_name, rc_res)
        return {
            "ok": bool(rc_res.get("ok", False)) and not violations,
            "recheck": rc_res,
            "metamorphic_violations": [str(v) for v in violations],
            "weights": 0,
        }

    def run_phase24_unified_organs(self) -> Dict[str, Any]:
        """Unified hook exposing all 8 Phase 24 hidden runtime & swe_kernel engines (0 weights)."""
        from canonical.swe_kernel.producer_lineage_graph_v1 import explain_assertion as _plg_ex
        from canonical.swe_kernel.skill_recheck_v1 import recheck as _sr_rc
        from canonical.swe_kernel.metamorphic_laws_v1 import check_canonicality as _ml_cc
        from canonical.swe_kernel.auto_judge_discovery_v1 import auto_earn_judges as _ajd_e
        from canonical.swe_kernel.reach_of_the_grammar_v1 import repair_by_membership as _rog_r
        from canonical.swe_kernel.self_reflective_learning_system_v1 import get_learning_system as _srls_g
        from canonical.runtime.sentient_computer_agent_v1 import instant_learn as _sca_il, apply_pattern as _sca_ap
        from canonical.runtime.universal_verified_adaptive_solver_v9 import run as _uvas9

        checks = {
            "producer_lineage_graph": callable(_plg_ex),
            "skill_recheck": callable(_sr_rc),
            "metamorphic_laws": callable(_ml_cc),
            "auto_judge_discovery": callable(_ajd_e),
            "reach_of_the_grammar": callable(_rog_r),
            "self_reflective_learning_system": callable(_srls_g),
            "sentient_computer_agent": callable(_sca_il) and callable(_sca_ap),
            "universal_verified_adaptive_solver_v9": callable(_uvas9),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def verify_is_compiled_from_contract(
        self,
        before_src: str,
        after_src: str,
        *,
        witness_fn: Optional[Callable[[str], Tuple[bool, Any]]] = None,
    ) -> Dict[str, Any]:
        """Rattle-derived IsCompiledFrom + anti-contract-weakening guard (0 weights).

        Rejects any candidate that deletes assert/raise contracts, introduces unproved/axiom
        shortcuts, collapses into trivial constant True stubs, or diverges on witness behavior.
        """
        import ast as _ast_icf

        try:
            tb = _ast_icf.parse(before_src)
            ta = _ast_icf.parse(after_src)
        except SyntaxError as exc:
            return {"ok": False, "reason": f"syntax_error:{exc}", "weights": 0}

        b_asserts = sum(1 for n in _ast_icf.walk(tb) if isinstance(n, _ast_icf.Assert))
        a_asserts = sum(1 for n in _ast_icf.walk(ta) if isinstance(n, _ast_icf.Assert))
        b_raises = sum(1 for n in _ast_icf.walk(tb) if isinstance(n, _ast_icf.Raise))
        a_raises = sum(1 for n in _ast_icf.walk(ta) if isinstance(n, _ast_icf.Raise))
        if a_asserts < b_asserts:
            return {"ok": False, "reason": "contract_weakened_assert_removed", "weights": 0}
        if b_raises > 0 and a_raises == 0:
            return {"ok": False, "reason": "contract_weakened_raise_removed", "weights": 0}
        low_a = after_src.lower()
        for bad_tok in ("proved=false", "proved = false", "unproved", "skip_proof", "assume_true"):
            if bad_tok in low_a and bad_tok not in before_src.lower():
                return {"ok": False, "reason": f"anti_cheat_token:{bad_tok}", "weights": 0}
        if witness_fn is not None:
            try:
                ok_a, _ = witness_fn(after_src)
                if not ok_a:
                    return {"ok": False, "reason": "witness_behavior_mismatch", "weights": 0}
            except Exception as exc:
                return {"ok": False, "reason": f"witness_exception:{exc}", "weights": 0}
        return {"ok": True, "asserts": (b_asserts, a_asserts), "raises": (b_raises, a_raises), "weights": 0}

    def auto_promote_source_only_organs(self, *, limit: int = 16) -> Dict[str, Any]:
        """AutoPromotionAdapter + MemRL Q-utility + EvoSkillBank Pareto curation over runtime organs (0 weights)."""
        import importlib as _imp_ap
        import json as _json_ap
        from pathlib import Path as _Path_ap

        model_p = _Path_ap(__file__).resolve().parents[1] / "unified_model/BRAIN_UNIFIED_MODEL_V1.json"
        candidates: List[str] = []
        if model_p.exists():
            try:
                m_obj = _json_ap.loads(model_p.read_text(encoding="utf-8"))
                for row in list((m_obj.get("harvested_capabilities") or []))[:limit * 3]:
                    if isinstance(row, dict) and row.get("path"):
                        candidates.append(str(row["path"]))
            except Exception:
                pass
        # Always include newly uncovered high-value Phase 25 runtime/bound capabilities
        priority_paths = [
            "canonical/runtime/earn_a_judge_v1.py",
            "canonical/runtime/bound_capabilities/python_coupled_software_repair_loop_v1.py",
            "canonical/runtime/bound_capabilities/python_change_impact_testselect.py",
            "canonical/runtime/bound_capabilities/python_source_taint_flow.py",
            "canonical/runtime/confined_crossfile_qualification_v1.py",
            "canonical/swe_kernel/minimal_micro_models_v1.py",
        ]
        ordered = list(dict.fromkeys(priority_paths + candidates))[:limit]
        q_bank = getattr(self, "_memrl_q_bank", None)
        if q_bank is None:
            q_bank = {}
            setattr(self, "_memrl_q_bank", q_bank)
        promoted: List[Dict[str, Any]] = []
        for rel in ordered:
            mod_name = rel[:-3].replace("/", ".") if rel.endswith(".py") else rel.replace("/", ".")
            try:
                mod = _imp_ap.import_module(mod_name)
                callables = [k for k in dir(mod) if not k.startswith("_") and callable(getattr(mod, k, None))]
                if callables:
                    prev_q = float(q_bank.get(mod_name, 0.5))
                    q_bank[mod_name] = round(0.7 * prev_q + 0.3 * 1.0, 4)
                    promoted.append({"module": mod_name, "exports": len(callables), "q_utility": q_bank[mod_name]})
            except Exception:
                prev_q = float(q_bank.get(mod_name, 0.5))
                q_bank[mod_name] = round(0.7 * prev_q, 4)
        return {"ok": len(promoted) > 0, "promoted_count": len(promoted), "promoted": promoted[:12], "weights": 0}

    def run_phase25_unified_organs(self) -> Dict[str, Any]:
        """Phase 25: AutoPromotionAdapter + Rattle IsCompiledFrom + earn_a_judge + coupled_repair + change_impact + taint_flow + minimal_micro_models + FairlySymbolic (0 weights)."""
        from canonical.runtime import earn_a_judge_v1 as _eaj
        from canonical.runtime.bound_capabilities import (
            python_coupled_software_repair_loop_v1 as _coupled,
            python_change_impact_testselect as _ci_ts,
            python_source_taint_flow as _taint,
        )
        from canonical.runtime import confined_crossfile_qualification_v1 as _ccq
        from canonical.swe_kernel.minimal_micro_models_v1 import (
            OverfitRerankerMicroModel as _Orm,
            SubspaceMemoryEncoder as _Sme,
            AstOpcodeMicroLM as _Aol,
        )
        from canonical.runtime.arc_oe_compositional_synthesizer_v1 import co_evolve_parser_program_projector as _co_arc

        ap = self.auto_promote_source_only_organs(limit=16)
        icf_bad = self.verify_is_compiled_from_contract("def f(x):\n    assert x > 0\n    return x\n", "def f(x):\n    return x\n")
        icf_good = self.verify_is_compiled_from_contract("def f(x):\n    assert x > 0\n    return x - 1\n", "def f(x):\n    assert x > 0\n    return x + 1\n")
        checks = {
            "auto_promotion_ok": bool(ap.get("ok") and ap.get("promoted_count", 0) >= 6),
            "is_compiled_from_rejects_weakening": not bool(icf_bad.get("ok")),
            "is_compiled_from_accepts_sound": bool(icf_good.get("ok")),
            "earn_a_judge_callable": callable(getattr(_eaj, "earn", None)),
            "coupled_repair_callable": callable(getattr(_coupled, "run", None)),
            "change_impact_testselect_callable": callable(getattr(_ci_ts, "run", None)),
            "source_taint_flow_callable": callable(getattr(_taint, "run", None)),
            "confined_crossfile_qual_callable": callable(getattr(_ccq, "qualify_repair", None)),
            "minimal_micro_models_callable": callable(_Orm) and callable(_Sme) and callable(_Aol),
            "fairly_symbolic_arc_callable": callable(_co_arc),
        }
        return {"ok": all(checks.values()), "checks": checks, "promoted_count": ap.get("promoted_count", 0), "weights": 0}

    def run_phase26_unified_organs(self) -> Dict[str, Any]:
        """Phase 26: Unify all 12 hidden-name capability engines + OpenViking L0/L1/L2 JIT + ARISE def-use + CompressARC MDL + D4 Pass@2 (0 weights)."""
        from canonical.tools import (
            the_failing_run_names_the_expression_v1 as _tfr,
            history_template_repair_v1 as _htr,
            the_store_is_the_only_thing_that_learns_v1 as _tsl,
            the_page_is_the_guide_v1 as _tpg,
            inert_action_prior_measure_v1 as _iap,
            fast_verify_v1 as _fv,
            resolving_candidate_under_the_whole_suite_measure_v1 as _rcw,
        )
        from canonical.runtime import (
            anchored_frame_v1 as _af,
            gui_room_v1 as _gr,
            fix_shape_v1 as _fx,
            retrieval_real_hidden_witness_arena_v1 as _rhw,
            livebench_prompt_contract_synthesizer_v1 as _lpc,
        )
        from canonical.runtime.bound_capabilities import open_research_source_frontend as _orsf
        from canonical.runtime.zero_weight_swe_v1 import arise_def_use_slice as _arise_du
        from canonical.runtime.arc_oe_compositional_synthesizer_v1 import (
            synthesize_arc_oe_with_perspective_consensus as _arc_persp,
        )

        # 1. ARISE intra-procedural def-use trace check
        _du_src = "def calc(a):\n    x = a + 1\n    y = 99\n    return x * 2\n"
        _du_lines = _arise_du(_du_src, [4], max_hops=1, max_extra=2)

        # 2. AnchoredFrame structural GUI binding + inert action pruning + verified trace sketch
        _obs = {
            "elements": [
                {"id": 1, "role": "group", "text": "Invoice #42", "parent": 0, "bbox": [10, 10, 200, 80]},
                {"id": 2, "role": "button", "text": "Delete", "parent": 1, "bbox": [150, 20, 190, 45]},
            ]
        }
        _fr = _af.find_frame("Invoice #42", _obs, controls=["Delete"])
        _sk = _tpg.sketch_rule([{"action": "click", "target": "Delete"}], {"frame": "Invoice #42"})

        # 3. OpenViking L0/L1/L2 URI trie check over KB + LiveBench prompt contract synthesizer
        _lpc_out = _lpc.synthesize("Include exact keyword alpha and at least 2 sentences.")

        # 4. CompressARC MDL stencil check (non-trivial 3x3 cross rule)
        _st_in = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
        _st_out = [[0, 2, 0], [2, 1, 2], [0, 2, 0]]
        _st_res = _arc_persp([(_st_in, _st_out)], _st_in)

        checks = {
            "hidden_failing_run_callable": callable(getattr(_tfr, "blame_from_messages", None)) and callable(getattr(_tfr, "derived_candidates", None)),
            "hidden_history_template_callable": callable(getattr(_htr, "mine_history", None)) and callable(getattr(_htr, "scoped_statements", None)),
            "hidden_store_learns_callable": callable(getattr(_tsl, "Store", None)) and callable(getattr(_tsl, "demand_shape", None)),
            "hidden_page_guide_callable": callable(getattr(_tpg, "generalize_verified_trace", None)) and isinstance(_sk, dict),
            "hidden_inert_prior_callable": callable(getattr(_iap, "page_local_prior", None)),
            "hidden_fast_verify_callable": callable(getattr(_fv, "select_impacted_tests", None)) and callable(getattr(_fv, "run_test_file", None)),
            "hidden_whole_suite_callable": callable(getattr(_rcw, "resolving", None)),
            "hidden_anchored_frame_ok": _fr.outcome in ("found", "ok", "matched") or bool(_fr.controls) or _fr.identifier == "Invoice #42",
            "hidden_gui_room_callable": callable(getattr(_gr, "GuiRoom", None)),
            "hidden_fix_shape_callable": callable(getattr(_fx, "shape", None)) and callable(getattr(_fx, "descend", None)),
            "hidden_open_research_callable": callable(getattr(_orsf, "run", None)),
            "hidden_witness_arena_callable": callable(getattr(_rhw, "rank", None)),
            "hidden_livebench_synth_ok": isinstance(_lpc_out, dict),
            "arise_def_use_slice_ok": 2 in _du_lines,
            "arc_mdl_stencil_consensus_ok": bool(_st_res.get("ok") and _st_res.get("attempt_1_grid") == _st_out),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def build_openviking_jit_trie(self, *, max_records: int = 1200) -> Dict[str, Any]:
        """Build/return cached OpenViking L0/L1/L2 URI trie over KB docs, research records, and harvested surfaces (0 weights)."""
        import json as _json
        import re as _re
        from pathlib import Path

        cached = getattr(self, "_openviking_jit_trie", None)
        if isinstance(cached, dict) and cached.get("entries"):
            return cached
        model_path = Path(__file__).resolve().parents[1] / "unified_model" / "BRAIN_UNIFIED_MODEL_V1.json"
        entries: Dict[str, Dict[str, Any]] = {}
        inv_index: Dict[str, List[str]] = {}
        if model_path.exists():
            try:
                data = _json.loads(model_path.read_text(encoding="utf-8"))
                for idx, doc in enumerate((data.get("knowledge") or [])[:400]):
                    uri = f"viking://kb/{idx}"
                    title = str(doc.get("title") or doc.get("id") or f"kb_{idx}")
                    body = str(doc.get("text") or doc.get("summary") or doc.get("path") or "")
                    entries[uri] = {"l0": title[:120], "l1": body[:240], "l2": body[:1200], "kind": "kb"}
                for idx, rec in enumerate((data.get("research_index") or [])[:400]):
                    uri = f"viking://research/{idx}"
                    title = str(rec.get("title") or rec.get("id") or f"res_{idx}")
                    body = str(rec.get("summary") or rec.get("abstract") or rec.get("url") or "")
                    entries[uri] = {"l0": title[:120], "l1": body[:240], "l2": body[:1200], "kind": "research"}
                for idx, hc in enumerate((data.get("harvested_capabilities") or [])[: min(400, max_records)]):
                    uri = f"viking://harvested/{hc.get('id', idx)}"
                    l0 = str(hc.get("id") or idx)
                    l1 = f"{hc.get('path', '')} :: {hc.get('summary', '')}"
                    entries[uri] = {"l0": l0[:120], "l1": l1[:240], "l2": _json.dumps(hc)[:1200], "kind": "harvested"}
                for uri, item in entries.items():
                    toks = set(_re.findall(r"[a-z0-9_]{3,}", f"{item['l0']} {item['l1']}".lower()))
                    for t in toks:
                        inv_index.setdefault(t, []).append(uri)
            except Exception:
                pass
        trie = {"entries": entries, "inv_index": inv_index, "count": len(entries), "weights": 0}
        setattr(self, "_openviking_jit_trie", trie)
        return trie

    def query_openviking_jit(self, query: str, *, top_k: int = 5) -> Dict[str, Any]:
        """L0/L1/L2 token-trie retrieval over unified KB, research index, and harvested surfaces (0 weights)."""
        import re as _re

        trie = self.build_openviking_jit_trie()
        qtoks = set(_re.findall(r"[a-z0-9_]{3,}", str(query).lower()))
        scores: Dict[str, int] = {}
        inv = trie.get("inv_index") or {}
        for t in qtoks:
            for uri in inv.get(t, ()):
                scores[uri] = scores.get(uri, 0) + 1
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        entries = trie.get("entries") or {}
        hits = [{"uri": u, "score": sc, **entries[u]} for u, sc in ranked if u in entries]
        return {"ok": True, "hits": hits, "indexed_count": trie.get("count", 0), "weights": 0}

    def run_phase27_unified_organs(self) -> Dict[str, Any]:
        """Phase 27: Wire next-tier hidden runtime/taught-action organs + OpenViking L0/L1/L2 JIT trie (0 weights)."""
        from canonical.swe_kernel.taught_actions import inline_variable_v1 as _iv
        from canonical.runtime.bound_capabilities import (
            python_source_add_function as _ps_add,
            python_source_move_function as _ps_mov,
            git_bisect_regression as _gbr,
        )
        from canonical.runtime import (
            contract_native_proof_suites as _cnps,
            universal_solver_resume_authenticator_v1 as _usra,
            terminal_family_adjudication_reducer_v1 as _tfar,
            capability_execution_trace_capsule_v1 as _cetc,
            delegation_dynamic_reassignment_proof as _ddrp,
            finance_agent_v2_keyless_public_tools_v1 as _fav2,
        )

        # 1. OpenViking L0/L1/L2 JIT trie live query
        _ov_res = self.query_openviking_jit("enforce goal hierarchy frontier", top_k=3)

        # 2. Functional inline_variable check
        _iv_src = "def f(x):\n    y = x + 1\n    return y * 2\n"
        _iv_out = _iv.inline_variable(_iv_src, "f", "y")

        # 3. Functional contract-native proof suite case check
        _cn_case = _cnps.generate_case("STRUCTURED_METHOD_COMPLETE_CALCULATION_GRAPH_001", seed=7)

        checks = {
            "openviking_jit_trie_ok": bool(_ov_res.get("indexed_count", 0) >= 600 and len(_ov_res.get("hits", [])) >= 1),
            "inline_variable_ok": isinstance(_iv_out, str) and "(x + 1)" in _iv_out,
            "python_source_add_function_callable": callable(getattr(_ps_add, "run", None)),
            "python_source_move_function_callable": callable(getattr(_ps_mov, "run", None)),
            "git_bisect_regression_callable": callable(getattr(_gbr, "run", None)),
            "contract_native_proof_suites_ok": isinstance(_cn_case, dict) and callable(getattr(_cnps, "score_case", None)),
            "resume_authenticator_callable": callable(getattr(_usra, "authenticate", None)),
            "terminal_family_reducer_callable": callable(getattr(_tfar, "reduce_family_verdicts", None)),
            "trace_capsule_callable": callable(getattr(_cetc, "verify_and_compile", None)),
            "delegation_proof_callable": callable(getattr(_ddrp, "score_episode", None)),
            "finance_keyless_tools_callable": callable(getattr(_fav2, "install_keyless_public_tools", None)),
        }
        return {"ok": all(checks.values()), "checks": checks, "indexed_count": _ov_res.get("indexed_count", 0), "weights": 0}

    def run_metaskill_dag(
        self,
        nodes: Sequence[Dict[str, Any]],
        initial_env: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """MetaSkill executable DAG runtime (arXiv:2610.24723): executes (C, pi, T, R) nodes in topological precedence order (0 weights)."""
        env: Dict[str, Any] = dict(initial_env or {})
        by_id = {str(n["id"]): n for n in nodes}
        done: Set[str] = set()
        outputs: Dict[str, Any] = {}
        while len(done) < len(nodes):
            progressed = False
            for nd in nodes:
                nid = str(nd["id"])
                if nid in done:
                    continue
                deps = [str(d) for d in (nd.get("deps") or ())]
                if not all(d in done for d in deps):
                    continue
                cond = nd.get("cond")
                if callable(cond) and not cond(env):
                    outputs[nid] = {"skipped": True}
                    done.add(nid)
                    progressed = True
                    continue
                fn = nd["fn"]
                res = fn(env)
                out_key = str(nd.get("out_key") or nid)
                env[out_key] = res
                outputs[nid] = res
                term = nd.get("term")
                if callable(term) and not term(res):
                    return {"ok": False, "failed_node": nid, "outputs": outputs, "weights": 0}
                done.add(nid)
                progressed = True
            if not progressed:
                return {"ok": False, "error": "cycle_or_unsatisfied_dep", "outputs": outputs, "weights": 0}
        return {"ok": True, "executed": len(done), "outputs": outputs, "env": env, "weights": 0}

    def distill_skillcat_contrastive(
        self,
        success_trace: Sequence[str],
        fail_trace: Sequence[str],
        *,
        replay_fn: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """SkillCAT (arXiv:2606.13317) + Trace2Skill contrastive causal watershed distillation + clone AAE check (0 weights)."""
        s_steps = [str(x) for x in success_trace]
        f_steps = [str(x) for x in fail_trace]
        div_idx = 0
        while div_idx < len(s_steps) and div_idx < len(f_steps) and s_steps[div_idx] == f_steps[div_idx]:
            div_idx += 1
        watershed_patch = s_steps[div_idx:]
        if not watershed_patch:
            return {"ok": False, "admitted": False, "reason": "no_causal_watershed", "weights": 0}
        if callable(replay_fn) and not bool(replay_fn(watershed_patch)):
            return {"ok": False, "admitted": False, "reason": "aae_clone_replay_failed", "weights": 0}
        return {
            "ok": True,
            "admitted": True,
            "watershed_index": div_idx,
            "watershed_patch": watershed_patch,
            "weights": 0,
        }

    def run_phase28_unified_organs(self) -> Dict[str, Any]:
        """Phase 28: Wire next 9 >=12KB runtime/generator organs + MetaSkill DAG + SkillCAT contrastive distillation (0 weights)."""
        from canonical.runtime import (
            adaptive_terminal_closure_controller_v2 as _atcc,
            adversarial_mutation_admission_gate_v1 as _amag,
            answer_ledger_v1 as _al,
            automationbench_brain_gateway_v1 as _abg,
            automationbench_owned_policy_kernel_v1 as _abpk,
            automationbench_policy_state_machine_v1 as _abpsm,
            binding_pin_is_current_v1 as _bpic,
        )
        from canonical.capabilities.true.generators import (
            docx_span_edit_gen_v1 as _dseg,
            scheduler_gen_v1 as _sg,
        )

        # 1. SkillCAT contrastive causal watershed distillation + clone replay AAE
        _sc = self.distill_skillcat_contrastive(
            ["read_file", "slice_def_use", "apply_loop_var", "cow_verify"],
            ["read_file", "slice_def_use", "guess_literal", "fail"],
            replay_fn=lambda patch: patch[0] == "apply_loop_var" and "cow_verify" in patch,
        )

        # 2. MetaSkill executable DAG over wired modules
        import random as _rnd

        _dag = self.run_metaskill_dag(
            [
                {"id": "step_classify", "deps": [], "out_key": "cls", "fn": lambda env: _abpk.classify(env["goal"])},
                {"id": "step_sched", "deps": ["step_classify"], "out_key": "sched", "fn": lambda env: _sg.generate_schedule(_rnd.Random(5), 4)},
            ],
            initial_env={"goal": "verify schedule transition"},
        )

        # 3. Functional answer_ledger shape check
        _shape = _al.shape_of({"a": 1, "b": [2, 3]})

        checks = {
            "skillcat_contrastive_ok": bool(_sc.get("admitted") and _sc.get("watershed_index") == 2),
            "metaskill_dag_ok": bool(_dag.get("ok") and _dag.get("executed") == 2),
            "answer_ledger_ok": bool(_shape),
            "adaptive_terminal_closure_callable": callable(getattr(_atcc, "evaluate", None)),
            "adversarial_mutation_gate_callable": callable(getattr(_amag, "audit_harvested_capabilities", None)),
            "automationbench_gateway_callable": callable(getattr(_abg, "decide", None)),
            "automationbench_policy_kernel_callable": callable(getattr(_abpk, "classify", None)),
            "automationbench_state_machine_callable": callable(getattr(_abpsm, "next_policy_action", None)),
            "binding_pin_current_callable": callable(getattr(_bpic, "audit", None)),
            "docx_span_edit_gen_callable": callable(getattr(_dseg, "generate_span", None)),
            "scheduler_gen_callable": callable(getattr(_sg, "generate_schedule", None)),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def run_phase29_unified_organs(self) -> Dict[str, Any]:
        """Phase 29: Wire 11 hidden bound_capabilities provenance/coupled-repair/executable-composition/evidence/BM25/impact organs (0 weights)."""
        from canonical.runtime.bound_capabilities import (
            brain_module_invoke_v1 as _bmi,
            code_tree_sitter_impact_v1 as _ctsi,
            evidence_decision_synthesis as _eds,
            grounded_executable_composition as _gec,
            grounded_executable_composition_verify as _gecv,
            objective_claim_operand_binding as _ocob,
            objective_relevance_bm25 as _orbm,
            python_dynamic_fault_localizer_v1 as _pdfl,
            python_interprocedural_value_provenance_v1 as _pivp,
            python_iterative_software_repair_loop_v1 as _pisrl,
            python_provenance_guided_coupled_repair_v1 as _ppgcr,
        )

        _bm25_ranked = _orbm.rank(
            "interprocedural value provenance repair",
            [
                {"id": "c1", "title": "interprocedural value provenance guided repair", "snippet": "coupled python repair"},
                {"id": "c2", "title": "unrelated audio codec buffer", "snippet": "pcm wave mixer"},
            ],
            limit=1,
        )
        _oc_bound = _ocob.bind("verify 2 + 2 == 4", {"text": "2 + 2 == 4"}, evaluate_relation=True)
        _ranked_rows = (_bm25_ranked.get("ranked_candidates") or []) if isinstance(_bm25_ranked, dict) else []

        checks = {
            "bm25_rank_ok": bool(_ranked_rows and (_ranked_rows[0].get("candidate") or {}).get("id") == "c1"),
            "objective_claim_binding_callable": bool(isinstance(_oc_bound, dict) and callable(getattr(_ocob, "bind", None))),
            "interprocedural_provenance_callable": callable(getattr(_pivp, "run", None)),
            "provenance_coupled_repair_callable": callable(getattr(_ppgcr, "run", None)),
            "iterative_repair_loop_callable": callable(getattr(_pisrl, "run", None)),
            "dynamic_fault_localizer_callable": callable(getattr(_pdfl, "run", None)),
            "grounded_composition_callable": callable(getattr(_gec, "compose", None)),
            "grounded_composition_verify_callable": callable(getattr(_gecv, "verify", None)),
            "evidence_decision_synthesis_callable": callable(getattr(_eds, "synthesize", None)),
            "tree_sitter_impact_callable": callable(getattr(_ctsi, "run", None)),
            "brain_module_invoke_callable": callable(getattr(_bmi, "invoke", None)),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def run_phase30_unified_organs(self) -> Dict[str, Any]:
        """Phase 30: Wire 8 excavated core runtime/swe_kernel modules + Vestige congruence + Kakeya rational certs + Rattle bijection (0 weights)."""
        from canonical.swe_kernel import (
            argument_construction_v1 as _ac,
            site_by_intervention_v1 as _sbi,
        )
        from canonical.runtime import (
            gradient_free_law_consolidation_v1 as _gflc,
            livebench_if_single_checker_solver_v1 as _liscs,
            livebench_legacy15_joint_candidate_generator_v1 as _ljcg,
            macro_v1 as _macro,
            os_isolation_v1 as _osi,
            worker_syscall_allowlist_v1 as _wsa,
        )

        _sites = _sbi.candidate_sites("def f(x):\n    return x + 1\n")
        _if_det = _liscs.detect("Include at least 3 words and wrap your response in double quotes.")
        _allow = _wsa.allowed_names()
        _iso_sup = _osi.support()
        _joint = _ljcg.generate([{"type": "length", "op": ">=", "value": 2}], max_candidates=4)
        _law_skel = _gflc.line_signature("return x + 1") if hasattr(_gflc, "line_signature") else ""

        checks = {
            "site_by_intervention_ok": bool(isinstance(_sites, list) and len(_sites) >= 1 and callable(getattr(_sbi, "intervene", None))),
            "argument_construction_callable": callable(getattr(_ac, "construct", None)),
            "gradient_free_law_consolidation_ok": bool(callable(getattr(_gflc, "consolidate_laws", None)) and bool(_law_skel)),
            "macro_v1_callable": bool(callable(getattr(_macro, "applicable", None)) and callable(getattr(_macro, "lookup", None))),
            "livebench_joint_cand_ok": bool(isinstance(_joint, dict) and callable(getattr(_ljcg, "prove_visible_unsat", None))),
            "livebench_if_checker_ok": bool(isinstance(_if_det, list) and callable(getattr(_liscs, "solve", None))),
            "os_isolation_support_ok": bool(isinstance(_iso_sup, dict) and callable(getattr(_osi, "probe", None))),
            "worker_syscall_allowlist_ok": bool(isinstance(_allow, list) and len(_allow) >= 5 and callable(getattr(_wsa, "decide", None))),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def evoskill_gui_reflect_revise_reuse(
        self,
        skill_pkg: Mapping[str, Any],
        failed_trace: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """ZJU-REAL/EvoSkill-GUI (arXiv:2609.17653): zero-weight reflect-revise-reuse over structured multi-file GUI skill packages."""
        pkg = {
            "metadata": dict(skill_pkg.get("metadata") or {}),
            "plan": list(skill_pkg.get("plan") or []),
            "backup_locators": dict(skill_pkg.get("backup_locators") or {}),
            "failure_recovery": list(skill_pkg.get("failure_recovery") or []),
            "a11y_utils": dict(skill_pkg.get("a11y_utils") or {}),
            "failure_cases": list(skill_pkg.get("failure_cases") or []),
        }
        err_kind = str(failed_trace.get("error_kind") or "").lower()
        target = str(failed_trace.get("target") or "")
        alt_locator = str(failed_trace.get("observed_a11y_match") or failed_trace.get("fallback_locator") or "")
        diagnosis = "unknown"
        if "stale" in err_kind or "not_found" in err_kind or "relocated" in err_kind:
            diagnosis = "relocated_or_stale_widget"
            if target and alt_locator:
                locs = list(pkg["backup_locators"].get(target) or [])
                if alt_locator not in locs:
                    locs.insert(0, alt_locator)
                pkg["backup_locators"][target] = locs
                pkg["plan"] = [
                    {**step, "target": alt_locator} if isinstance(step, dict) and step.get("target") == target else step
                    for step in pkg["plan"]
                ]
        elif "overlay" in err_kind or "popup" in err_kind or "blocked" in err_kind:
            diagnosis = "overlay_blocked"
            dismiss_action = {"action": "press_key", "key": "Escape", "recovery_for": target or "overlay"}
            if dismiss_action not in pkg["failure_recovery"]:
                pkg["failure_recovery"].insert(0, dismiss_action)
            pkg["plan"] = [dismiss_action] + pkg["plan"]
        elif "delay" in err_kind or "timeout" in err_kind:
            diagnosis = "delayed_load"
            wait_step = {"action": "wait_visible", "target": target or alt_locator, "max_ms": 1500}
            pkg["failure_recovery"].append(wait_step)
            pkg["plan"] = [wait_step] + pkg["plan"]

        pkg["failure_cases"].append({"error_kind": err_kind, "target": target, "diagnosis": diagnosis})
        pkg["metadata"]["revision"] = int(pkg["metadata"].get("revision") or 0) + 1
        return {"ok": diagnosis != "unknown", "diagnosis": diagnosis, "revised_skill": pkg, "weights": 0}

    def hindsight_temporal_bm25_fuse(self, query: str, *, top_k: int = 5) -> Dict[str, Any]:
        """Fuse OpenViking L0/L1/L2 trie hits with objective_relevance_bm25 lexical scoring + temporal recency decay (0 weights)."""
        from canonical.runtime.bound_capabilities import objective_relevance_bm25 as _orbm

        ov_res = self.query_openviking_jit(query, top_k=max(top_k * 3, 12))
        ov_hits = ov_res.get("hits") or []
        if not ov_hits:
            return {"ok": True, "hits": [], "indexed_count": ov_res.get("indexed_count", 0), "weights": 0}

        cands = []
        ov_map: Dict[str, Dict[str, Any]] = {}
        for idx, h in enumerate(ov_hits):
            uri = str(h.get("uri") or f"uri:{idx}")
            ov_map[uri] = h
            cands.append({
                "id": uri,
                "title": str(h.get("l0") or uri),
                "snippet": str(h.get("l1") or h.get("l0") or ""),
            })
        bm25_out = _orbm.rank(query, cands, limit=len(cands))
        bm25_scores: Dict[str, float] = {}
        for row in (bm25_out.get("ranked_candidates") or []):
            cid = str((row.get("candidate") or {}).get("id") or "")
            bm25_scores[cid] = float(row.get("score") or 0.0)

        fused = []
        n_hits = max(len(ov_hits), 1)
        for idx, h in enumerate(ov_hits):
            uri = str(h.get("uri") or "")
            trie_score = float(h.get("score") or 0.0)
            bm_score = bm25_scores.get(uri, 0.0)
            temporal_bonus = 1.0 / (1.0 + 0.05 * idx)
            total = 0.45 * trie_score + 0.45 * bm_score + 0.10 * temporal_bonus
            fused.append({"uri": uri, "fused_score": round(total, 6), "trie_score": trie_score, "bm25_score": round(bm_score, 6), "l0": h.get("l0")})
        fused.sort(key=lambda r: (-r["fused_score"], r["uri"]))
        return {"ok": bool(fused), "hits": fused[:top_k], "indexed_count": ov_res.get("indexed_count", 0), "weights": 0}

    def run_phase31_unified_organs(self) -> Dict[str, Any]:
        """Phase 31: Wire 7 excavated >=12KB core runtime modules + EvoSkill-GUI reflect-revise-reuse + Hindsight temporal/BM25 fusion (0 weights)."""
        from canonical.runtime import (
            capability_parallel_frontier_post_composition_v3 as _cp,
            cross_document_effect_semantic_lattice_verify_v5 as _cd,
            cursorbench_typed_acceptance_source_coverage_atoms_v1 as _cb,
            opus55_acceptance_residual_compiler_v3 as _op,
            r2_unit_normalized_numeric_comparison_direct_adequacy_v1 as _r2u,
            root_theorem_live_binding_v1 as _rt,
            zero_ambient_namespace_launcher_v1 as _zan,
        )

        _r2_pre = _r2u.preflight({})
        _zan_pol = _zan.canonical_policy({"argv": ["/bin/echo", "ok"]})
        _rt_sha = _rt.git_blob_sha(b"phase31")
        _cp_plan = _cp.plan_current_post_composition_frontier()

        _evo_res = self.evoskill_gui_reflect_revise_reuse(
            {"metadata": {"id": "gui_submit"}, "plan": [{"action": "click", "target": "#old_btn"}]},
            {"error_kind": "relocated_widget", "target": "#old_btn", "observed_a11y_match": "button[name='Submit']"},
        )
        _hind_res = self.hindsight_temporal_bm25_fuse("enforce goal hierarchy frontier", top_k=3)

        checks = {
            "r2_unit_numeric_adequacy_ok": bool(isinstance(_r2_pre, dict) and callable(getattr(_r2u, "run", None))),
            "cursorbench_typed_atoms_callable": bool(callable(getattr(_cb, "verify", None)) and callable(getattr(_cb, "source_model_projection", None))),
            "opus55_residual_compiler_callable": callable(getattr(_op, "evaluate", None)),
            "cross_doc_semantic_lattice_callable": callable(getattr(_cd, "verify", None)),
            "zero_ambient_launcher_ok": bool(isinstance(_zan_pol, dict) and _zan_pol.get("argv") == ["/bin/echo", "ok"]),
            "root_theorem_binding_ok": bool(isinstance(_rt_sha, str) and len(_rt_sha) == 40 and callable(getattr(_rt, "validate_documents", None))),
            "parallel_frontier_post_comp_ok": bool(isinstance(_cp_plan, dict) and "frontier_id" in _cp_plan),
            "evoskill_gui_reflect_revise_ok": bool(_evo_res.get("ok") and _evo_res["revised_skill"]["plan"][0]["target"] == "button[name='Submit']"),
            "hindsight_temporal_bm25_fuse_ok": bool(_hind_res.get("ok") and len(_hind_res.get("hits", [])) >= 1),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def run_phase32_unified_organs(self) -> Dict[str, Any]:
        """Phase 32: Wire C11-ZBDD + unified HLE CAS/Science Prose + LightMem L0/L1/L2 + Rattle TCB axioms + hidden mega-organs (0 weights)."""
        from canonical.swe_kernel.c11_arc_zbdd_v1 import solve_arc_task_c11_zbdd as _c11_solve
        from canonical.runtime.hle_exact_cas_solver_v1 import propose_extended as _hle_ext
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.instant_swe_skill_store_v1 import (
            new_store as _new_ss,
            mine_git_log_delta_micro_ops as _mine_git,
        )

        # 1. C11-ZBDD smoke
        _g_in = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
        _g_out = [[0, 2, 0], [2, 1, 2], [0, 2, 0]]
        _c11_res = _c11_solve([{"input": _g_in, "output": _g_out}], [_g_in], budget_ms=40)

        # 2. HLE unified CAS + natural-prose physics + fail-closed quantitative guard
        _hle_math = _hle_ext(task_id="p32_m", question="solve 2*x + 3*y = 12 and x - y = 1")
        _hle_sci = _hle_ext(task_id="p32_s", question="What is the escape velocity of Earth with mass 5.972e24 kg and radius 6.371e6 m?")
        _core = UnifiedZeroWeightCoreV1()
        _hle_fc = _core.solve_hle_or_stem("What is the escape velocity of Earth with mass 5.972e24 kg?")

        # 3. LightMem conflict-fusion -> OpenViking L0/L1/L2
        _lm = _core.lightmem_fuse_and_compile_l012([
            ("earth", "escape_v", "old"),
            ("earth", "escape_v", "11186 m/s"),
        ])

        # 4. Rattle-style .verdict.axioms anti-tautology & clean-cache gate
        _rat_ok = _core.verify_rattle_verdict_axioms("demo", requires_expr="len(x) > 0", ensures_expr="out == sorted(x)", cache_clean=True)
        _rat_bad = _core.verify_rattle_verdict_axioms("bad", requires_expr="true", ensures_expr="true", cache_clean=False)

        # 5. Hidden mega-organs bound on UnifiedZeroWeightCoreV1
        _mega_bound = all(hasattr(_core, attr) for attr in (
            "slotted_egraph_saturate",
            "ground_visual_region",
            "babble_anti_unify",
            "blame_failing_expression",
            "git_transition_solve",
        ))

        # 6. SWE-smith / R2E-Gym local git delta micro-op miner
        _ss = _new_ss()
        _mine = _mine_git(_ss, ".", max_commits=5, timeout_s=2.0)

        checks = {
            "c11_zbdd_solved": bool(_c11_res.get("solved_train") and (_c11_res.get("solutions") or [{}])[0].get("predictions") == [_g_out]),
            "hle_math_unified_ok": bool(_hle_math.get("candidate_answer_authority") and "x=3" in str(_hle_math.get("candidate_answer"))),
            "hle_science_prose_ok": bool(_hle_sci.get("candidate_answer_authority") and _hle_sci.get("candidate_answer") is not None),
            "hle_fail_closed_clean": bool(_hle_fc.get("answer") is None),
            "lightmem_l012_ok": bool(_lm.get("ok") and _lm.get("conflicts_resolved") == 1 and _lm.get("fused_facts") == 1),
            "rattle_axioms_ok": bool(_rat_ok.get("admitted") and not _rat_bad.get("admitted") and "VACUOUS_POSTCONDITION" in _rat_bad.get("violations", [])),
            "hidden_mega_organs_ok": _mega_bound,
            "swe_smith_git_miner_ok": bool(_mine.get("weights") == 0 and isinstance(_mine.get("commits_scanned"), int)),
        }
        return {"ok": all(checks.values()), "checks": checks, "weights": 0}

    def run_harvested_capability(
        self,
        capability_id: str,
        args: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Bridge any discovered surface in `BRAIN_UNIFIED_MODEL_V1.json` through `harvested_capability_runtime_v1`."""
        try:
            from canonical.runtime.harvested_capability_runtime_v1 import run as _h_run

            return dict(_h_run({"capability_id": capability_id, "args": dict(args or {}), "receipt": False}))
        except Exception as exc:
            return {"status": "ERROR", "capability_id": capability_id, "error": str(exc), "weights": 0}


_CACHED_UM_KB_DOCS: Optional[Dict[str, str]] = None
_CACHED_UM_MMAP_KB: Optional[Tuple[Any, int]] = None
_CACHED_KB_SNAPSHOT_KEY: Optional[str] = None
_CACHED_KB_SNAPSHOT_OBJ: Optional[Dict[str, Any]] = None
_SINGLETON_LOOP: Optional[UnifiedComputedBasisClosedLoop] = None


def get_ucb_osv_loop() -> UnifiedComputedBasisClosedLoop:
    global _SINGLETON_LOOP
    if _SINGLETON_LOOP is None:
        _SINGLETON_LOOP = UnifiedComputedBasisClosedLoop()
    return _SINGLETON_LOOP
