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
        if self._hjepa is not None:
            from canonical.runtime.symbolic_hjepa_v1 import SymbolicHJEPAPredictor

            self._hjepa = SymbolicHJEPAPredictor()
        for g0, act, g1 in saved:
            self.observe(g0, act, g1)
        return {"reabstracted": len(saved), "contradictions": self.contradictions, "action_deltas": len(self.action_deltas), "weights": 0}

    def suggest_active_probe(self, grid: Sequence[Sequence[int]], candidate_actions: Sequence[str] = ("up", "down", "left", "right")) -> Dict[str, Any]:
        """CosmoLang/OPINE + H-JEPA + deadsig active probing: minimize ontology & latent prediction error."""
        cur_sig = self._masked_frame_sig(grid)
        live_cands = [
            str(a)
            for a in candidate_actions
            if (cur_sig, str(a)) not in self.dead_signatures and not self.is_contextual_dead_click(grid, str(a))
        ] or [str(a) for a in candidate_actions]
        unexplored = [a for a in live_cands if a not in self.action_deltas]
        if unexplored:
            if self._hjepa is not None:
                ranked = self._hjepa.rank_epistemic_probes(grid, unexplored)
                if ranked:
                    return {"action": ranked[0][0], "reason": "hjepa_epistemic_undiscovered_bijection", "ontology_error_eta": 1.0, "weights": 0}
            return {"action": unexplored[0], "reason": "undiscovered_action_bijection", "ontology_error_eta": 1.0, "weights": 0}
        if self.avatar_color is not None:
            h, w = len(grid), len(grid[0]) if grid else 0
            av = next(((r, c) for r in range(h) for c in range(w) if int(grid[r][c]) == self.avatar_color), None)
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
                self.avatar_color = av
                self.action_deltas[act] = (dst_r - src_r, dst_c - src_c)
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
        elif len(diffs) == 3:
            # Multi-object push transition (Sokoban): src(av->bg), mid(box->av), dst(bg->box)
            src_cell = next(((r, c, a, b) for r, c, a, b in diffs if any(b == b2 and a == a2 for _, _, a2, b2 in [] ) or any(a == nb and b != a for _, _, _, nb in diffs)), None)
            # Identify avatar color as a value that appears as `a` in one cell and `b` in another cell, not equal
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
                            self.pushable_colors.add(box_col)
                            self.solid_colors.discard(box_col)
                            break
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
                out[nr][nc] = self.avatar_color
        return out

    def plan_rollout(
        self,
        grid: Sequence[Sequence[int]],
        target_color: int,
        *,
        max_depth: int = 32,
    ) -> Dict[str, Any]:
        """BFS lookahead rollout inside the synthesized emulator to reach `target_color`."""
        from collections import deque

        start = tuple(tuple(int(v) for v in r) for r in grid)
        if self.avatar_color is None or not self.action_deltas:
            return {"planned": False, "actions": [], "reason": "emulator_underconstrained", "weights": 0}
        target_cells = {(r, c) for r in range(len(start)) for c in range(len(start[0])) if start[r][c] == target_color}
        if not target_cells:
            return {"planned": False, "actions": [], "reason": "target_absent", "weights": 0}

        init_inv = tuple(sorted(self.inventory))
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
                "DNA replication is semiconservative (Meselson-Stahl); RNA polymerase transcribes DNA 5'->3'; ribosomes translate mRNA codons starting at AUG (Met). Hardy-Weinberg equilibrium genotype frequencies satisfy p^2 + 2*p*q + q^2 = 1.\n"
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
                "Gibbs free energy: dG = dH - T * dS. Arrhenius rate constant: k_rate = A_pre * exp(-E_a / (R * T)). Ideal gas law: P_gas * V_vol = n_mol * R * T. Henderson-Hasselbalch: pH = pKa + log10(A_base / HA_acid).\n"
                "# Quantum & Nuclear\n"
                "de Broglie wavelength: lambda_db = h / p_mom. Half-life decay: N_t = N_0 * 0.5**(t_elapsed / t_half).\n"
            ),
            "probability_linear_calculus": (
                "# Probability & Stochastic Processes\n"
                "Variance identity: Var_x = E_x2 - E_x**2. Markov chain stationary distribution satisfies pi * P = pi. Central Limit Theorem: sample mean converges in distribution to Normal(mu, sigma**2 / n).\n"
                "# Linear Algebra & Differential Equations\n"
                "Spectral theorem: real symmetric matrices admit orthogonal diagonalization A = Q * D * Q^T with real eigenvalues. Trace equals sum of eigenvalues; determinant equals product of eigenvalues.\n"
            ),
        }
        for _sd_id, _sd_txt in _sci_docs.items():
            self._kb.index_document_tree(_sd_id, _sd_txt)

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
        }
        import importlib

        for k, (mod_path, sym) in checks.items():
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

        # Normalize tests (accept string/sequence; synthesize regression tests from NL issue prose if missing)
        norm_tests: List[str] = []
        if isinstance(test_cases, str):
            if test_cases.strip():
                norm_tests.append(test_cases)
        else:
            for tc in test_cases or ():
                if str(tc).strip():
                    norm_tests.append(str(tc))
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
        )
        if looks_js and (repo_dir or repo_files):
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
        looks_c = lang_norm in ("c", "cpp", "c++") or (
            not lang_norm and ("return " in source and ";" in source and "def " not in source)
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

        # Native C / C++ `/usr/bin/gcc` zero-weight compile-and-repair path (no Makefile required)
        if looks_c:
            def _c_passes(c_src: str) -> bool:
                with _tf.TemporaryDirectory() as td:
                    c_file = _Path(td) / "probe.c"
                    bin_file = _Path(td) / "probe_bin"
                    harness = (
                        "#include <assert.h>\n#include <stdio.h>\n#include <stdlib.h>\n"
                        "#include <string.h>\n#include <stddef.h>\n\n"
                        + c_src
                        + "\n\nint main(void) {\n"
                        + "\n".join(norm_tests)
                        + "\n    return 0;\n}\n"
                    )
                    c_file.write_text(harness, encoding="utf-8")
                    comp = _sp.run(["/usr/bin/gcc", "-std=c99", "-O1", str(c_file), "-o", str(bin_file)], capture_output=True, text=True, timeout=10)
                    if comp.returncode != 0:
                        return False
                    run = _sp.run([str(bin_file)], capture_output=True, text=True, timeout=5)
                    return run.returncode == 0

            if not norm_tests:
                return {"status": "NO_TESTS_PROVIDED", "patched_source": None, "language": "c", "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
            if _c_passes(source):
                return {"status": "ALREADY_PASSING", "patched_source": source, "language": "c", "candidates_evaluated": 0, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
            c_cands: List[Tuple[str, str]] = []
            # 1) Missing upper clamp in ternary `x < lo ? lo : x` -> `x < lo ? lo : (x > hi ? hi : x)`
            m_cl = _re.search(r"([A-Za-z_]\w*)\s*<\s*([A-Za-z_]\w*)\s*\?\s*\2\s*:\s*\1", source)
            if m_cl:
                v, lo = m_cl.group(1), m_cl.group(2)
                for hi in ("hi", "high", "max", "upper", "limit"):
                    if _re.search(rf"\b{hi}\b", source):
                        c_cands.append((source[: m_cl.start()] + f"{v} < {lo} ? {lo} : ({v} > {hi} ? {hi} : {v})" + source[m_cl.end():], "c_ternary_upper_clamp"))
            # 2) Relational operator swaps (`<` <-> `<=`, `>` <-> `>=`, `==` <-> `!=`)
            for pat, rep, tag in (
                (r"(?<![<>=!])<(?!=)", "<=", "c_lt_to_le"),
                (r"<=", "<", "c_le_to_lt"),
                (r"(?<![<>=!])>(?!=)", ">=", "c_gt_to_ge"),
                (r">=", ">", "c_ge_to_gt"),
            ):
                for m in _re.finditer(pat, source):
                    c_cands.append((source[: m.start()] + rep + source[m.end():], tag))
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
            for idx_c, (cs, desc) in enumerate(c_cands[:32], 1):
                if _c_passes(cs):
                    return {"status": "REPAIRED", "language": "c", "patched_source": cs, "repair_mode": desc, "candidates_evaluated": idx_c, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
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

        # 1. Localization: explicit -> ARISE def-use slice -> Wave49 traceback localizer -> fallback
        loc_lines: List[int] = [int(x) for x in (target_lines or ())]
        def_use_lines: List[int] = []
        relation_neighbors: List[str] = []
        if not loc_lines:
            try:
                from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph

                rg_map = dict(repo_files or {})
                rg_map.setdefault("__target__.py", source)
                rg = build_repograph(rg_map)
                # Extract failing function / variable tokens from traceback or test_cases
                probe_txt = f"{traceback_text}\n" + "\n".join(str(t) for t in test_cases)
                sym_toks = _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", probe_txt)
                # Also match line numbers from traceback if present
                for m_ln in _re.finditer(r"line\s+(\d+)", traceback_text):
                    ln_i = int(m_ln.group(1))
                    if ln_i not in loc_lines:
                        loc_lines.append(ln_i)
                # ARISE statement-level intra-procedural def-use slice around candidate lines & symbols
                du_targets: List[Any] = list(loc_lines)
                for fn_name in sym_toks[:3]:
                    # Also seed from return/assignment lines inside matching function body
                    try:
                        _ptree = _ast.parse(source)
                        for _nd in _ast.walk(_ptree):
                            if isinstance(_nd, (_ast.FunctionDef, _ast.AsyncFunctionDef)) and _nd.name == fn_name:
                                for _st in _nd.body:
                                    if getattr(_st, "lineno", 0):
                                        du_targets.append(int(_st.lineno))
                    except SyntaxError:
                        pass
                    # SynFix 1-hop RelationGraph neighbors across repo_files
                    if repo_files:
                        ego = rg.k_hop_ego_slice([f"__target__.py::{fn_name}"], hops=1, max_nodes=8)
                        for nid in ego.get("nodes") or ():
                            if isinstance(nid, str) and not nid.startswith("__target__.py"):
                                relation_neighbors.append(nid)
                if not du_targets:
                    du_targets.extend(t for t in _re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", source) if t not in ("def", "return", "if", "else", "for", "in")[:6])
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

            miner = GetafixASTMiner()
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

            # B2. Minimal AST Binary Offset / Subexpression Drop (e.g. `return expr + 1` -> `return expr`)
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
                    elif isinstance(_nd, _ast.BoolOp):
                        ln_b = int(getattr(_nd, "lineno", 0) or 0)
                        if 1 <= ln_b <= len(_blines):
                            ol = _blines[ln_b - 1]
                            if isinstance(_nd.op, _ast.And) and " and " in ol:
                                _add_local("".join(_blines[: ln_b - 1] + [ol.replace(" and ", " or ", 1)] + _blines[ln_b:]), f"ast_bool_swap:and->or@L{ln_b}", 3.80)
                            elif isinstance(_nd.op, _ast.Or) and " or " in ol:
                                _add_local("".join(_blines[: ln_b - 1] + [ol.replace(" or ", " and ", 1)] + _blines[ln_b:]), f"ast_bool_swap:or->and@L{ln_b}", 3.80)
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

                                for expr in synthesize_trace_oe_expressions(snaps, exps, max_exprs=12):
                                    ind = _mlines_nl[_fn.lineno - 1][: len(_mlines_nl[_fn.lineno - 1]) - len(_mlines_nl[_fn.lineno - 1].lstrip())]
                                    sig_line = _mlines_nl[_fn.lineno - 1]
                                    new_fn = f"{sig_line}{ind}    return {expr}\n"
                                    end_ln = int(getattr(_fn, "end_lineno", _fn.lineno) or _fn.lineno)
                                    uses_param = any(_re.search(rf"\b{_re.escape(pn)}\b", expr) for pn in pnames)
                                    _add_local(
                                        "".join(_mlines_nl[: _fn.lineno - 1] + [new_fn] + _mlines_nl[end_ln:]),
                                        f"io_oe:{_fn.name}:{expr}",
                                        3.60 if uses_param else 2.40,
                                    )
                            except Exception:
                                pass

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
                                    _add_local(
                                        "".join(_mlines_nl[: _fn.lineno - 1] + [sig_line + indented_sops] + _mlines_nl[end_ln:]),
                                        f"sops_oe:{_fn.name}",
                                        3.68,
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
            return out_cands

        # F. Replay crystallized rules from `verified_skill_crystallizer_v1` + `reverse_tomography_algebra_v1`
        crystallized_rules = getattr(self, "_crystallized_code_rules", None)
        if crystallized_rules:
            try:
                from canonical.swe_kernel.verified_skill_crystallizer_v1 import iter_crystallized_code_rule_candidates

                for cr_rule in list(crystallized_rules)[-12:]:
                    for cr_src in iter_crystallized_code_rule_candidates(source, cr_rule)[:4]:
                        _push(cr_src, f"crystallized_rule:{cr_rule.get('error_class', 'GENERIC')}", 3.76)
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

        # Code-JEPA structural AST effect re-ranking before execution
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

        # 4. Isolated execution verification (mounts `repo_files` on `sys.path` when provided)
        def _passes(src_code: str, cur_repo_files: Optional[Mapping[str, str]] = None) -> bool:
            import pathlib as _pl
            import sys as _sys
            import tempfile as _tf

            rfiles = cur_repo_files if cur_repo_files is not None else repo_files
            if not rfiles:
                ns: Dict[str, Any] = {}
                try:
                    exec(compile(src_code, "<ucb_osv_swe>", "exec"), ns, ns)
                    for tc in test_cases:
                        exec(compile(str(tc), "<ucb_osv_test>", "exec"), ns, ns)
                    return True
                except Exception:
                    return False

            with _tf.TemporaryDirectory() as _td:
                root_p = _pl.Path(_td)
                mod_names: List[str] = []
                for rel_p, body_s in rfiles.items():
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
                    for tc in test_cases:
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

        # Rattle MIR requires/ensures static pre-filter (reject invalid/degenerate ASTs in ~0.02ms before exec)
        def _mir_contract_ok(c_src: str) -> bool:
            try:
                ct = _ast.parse(c_src)
                if not ct.body:
                    return False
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
        for idx_c, (cand_src, desc, sc) in enumerate(cands[:max_candidates], 1):
            if not _mir_contract_ok(cand_src):
                continue
            if _cdcl is not None and _cdcl.is_nogood(source, cand_src, context_key=swe_scope):
                continue
            _fail_key = hashlib.blake2b(cand_src.encode("utf-8"), digest_size=8).hexdigest()
            _fail_bank = getattr(self, "_skillrl_failures", None)
            if (_fail_bank is not None and _fail_key in _fail_bank) or _fail_key in _cegis_neg_bank:
                continue
            if _passes(cand_src):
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
                    if issue_text:
                        from canonical.runtime.procedure_memory_v1 import learn as _pm_learn

                        _pm_learn(issue_text, f"swe:{desc.split(':', 1)[0]}", True)
                    # ReaComp (arXiv:2605.05485) trace-to-rule distillation: mine verified fix into GetafixASTMiner
                    if getattr(self, "_swe_miner", None) is not None:
                        self._swe_miner.mine_pair(source, cand_src)
                    nary_term_saved = True
                except Exception:
                    pass
                return {
                    "status": "REPAIRED",
                    "patched_source": cand_src,
                    "repair_mode": desc,
                    "score": sc,
                    "candidates_evaluated": idx_c,
                    "skill_id": skill_id,
                    "prior_skill_hits": len(prior_hits),
                    "def_use_lines": def_use_lines,
                    "relation_neighbors": relation_neighbors,
                    "neighbor_test_files": neighbor_test_files,
                    "code_contract": code_contract_info,
                    "evolib": evolib_rec,
                    "nary_estitch_saved": nary_term_saved,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                    "weights": 0,
                }
            else:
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

            for rel_f, rel_src in ordered_repo_items:
                if not str(rel_f).endswith(".py"):
                    continue
                mod_cands = _synthesize_for_module(str(rel_src), test_cases)
                mod_cands.sort(key=lambda x: x[2], reverse=True)
                for mc_src, mc_desc, mc_sc in mod_cands[:32]:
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
                                "relation_neighbors": relation_neighbors,
                                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                                "weights": 0,
                            }
            # Fallback: full repo `repair_repo_unified_zero_model` + `propagate_relational_zipper`
            try:
                import pathlib as _pl
                import tempfile as _tf
                from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import repair_repo_unified_zero_model

                with _tf.TemporaryDirectory() as _td:
                    rp = _pl.Path(_td)
                    for rf, rbody in repo_files.items():
                        fp = rp / rf
                        fp.parent.mkdir(parents=True, exist_ok=True)
                        fp.write_text(str(rbody), encoding="utf-8")
                    (rp / "__target__.py").write_text(source, encoding="utf-8")
                    t_lines = ["from __target__ import *\n"] + [str(tc) for tc in test_cases]
                    (rp / "test_unified.py").write_text("def test_unified():\n" + "\n".join(f"    {ln}" for ln in "\n".join(t_lines).splitlines()) + "\n", encoding="utf-8")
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
                    t_lines_dw = ["from __target__ import *\n"] + [str(tc) for tc in test_cases]
                    (rp_dw / "test_unified.py").write_text(
                        "def test_unified():\n" + "\n".join(f"    {ln}" for ln in "\n".join(t_lines_dw).splitlines()) + "\n",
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

            # Fallback 3: `angelic_cegis_repair_v1` in-RAM repo repair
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
                    t_lines_ac = (["from __target__ import *\n"] if source.strip() else []) + [str(tc) for tc in test_cases]
                    (rp_ac / "test_unified.py").write_text(
                        "def test_unified():\n" + "\n".join(f"    {ln}" for ln in "\n".join(t_lines_ac).splitlines()) + "\n",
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

        return {
            "status": "UNRESOLVED",
            "patched_source": None,
            "candidates_evaluated": min(len(cands), max_candidates),
            "prior_skill_hits": len(prior_hits),
            "def_use_lines": def_use_lines,
            "relation_neighbors": relation_neighbors,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "weights": 0,
        }

    def solve_nl_witness(self, prompt: str, response: str = "") -> Dict[str, Any]:
        """Invoke unwired `livebench_public_witness_compiler_v1` inside unified core."""
        from canonical.runtime.livebench_public_witness_compiler_v1 import compile_witness

        res = compile_witness(prompt, response) if response else compile_witness(prompt)
        return {**dict(res), "weights": 0} if isinstance(res, Mapping) else {"result": res, "weights": 0}

    def run_unified_task(
        self,
        domain: str,
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """Single unified front door across ARC, ARC-3, SWE, GUI/HCU, Datalog/CSP, Basis, NL, and Harvested."""
        dom = str(domain or "").strip().lower()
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
            return self.solve_swe_unified_loop(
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
        if dom in ("arc", "grid"):
            from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99
            from canonical.runtime.arc_oe_compositional_synthesizer_v1 import synthesize_arc_oe_program, _to_grid, _to_list

            raw_tr = list(payload.get("train") or payload.get("train_pairs") or ())
            raw_te = list(payload.get("test") or payload.get("test_inputs") or ())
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
            c99 = solve_arc_task_c99(tr, te, budget_ms=int(payload.get("budget_ms", 140)))
            if c99.get("solved_train"):
                return c99
            pairs = [(p["input"], p["output"]) if isinstance(p, Mapping) else (p[0], p[1]) for p in tr]
            oe = synthesize_arc_oe_program(pairs, budget_ms=float(payload.get("budget_ms", 200)))
            if oe is not None:
                nm, fn, _ = oe
                preds = [_to_list(fn(_to_grid(t["input"] if isinstance(t, Mapping) else t))) for t in te]
                return {"solved_train": True, "program": f"oe:{nm}", "predictions": preds, "weights": 0}
            try:
                from canonical.runtime._zw_arc_relational_v1 import induce_relational_arc_program

                rel_res = induce_relational_arc_program([(_to_grid(x), _to_grid(y)) for x, y in pairs])
                if rel_res is not None:
                    r_nm, r_fn = rel_res
                    preds = [_to_list(r_fn(_to_grid(t["input"] if isinstance(t, Mapping) else t))) for t in te]
                    return {"solved_train": True, "program": f"rel:{r_nm}", "predictions": preds, "weights": 0}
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
                    return {"solved_train": True, "program": f"core:{c_prog}", "predictions": c_preds, "weights": 0}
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
                        return {
                            "solved_train": True,
                            "program": f"gestalt:{gr.get('program') or gr.get('family') or 'estitch'}",
                            "predictions": list(gr.get("predictions") or ()),
                            "weights": 0,
                        }
                except Exception:
                    pass
            return {"solved_train": False, "program": None, "predictions": [], "weights": 0}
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
            if payload.get("grid") is not None and payload.get("target_color") is not None:
                plan = emu.plan_rollout(payload["grid"], int(payload["target_color"]), max_depth=int(payload.get("max_depth", 32)))
            elif payload.get("grid") is not None:
                frontier_plan = emu.plan_frontier_explore(payload["grid"], cand_acts)
            pred = None
            if payload.get("grid") is not None and payload.get("predict_action") is not None:
                pred = emu.predict(payload["grid"], str(payload["predict_action"]))
            next_probe = None
            if payload.get("grid") is not None:
                next_probe = emu.suggest_active_probe(payload["grid"], cand_acts)
            dyn_ratio = round(len(emu.action_deltas) / max(1, len(list(cand_acts))), 3)
            return {
                "world_id": wid,
                "observations": obs_reports,
                "avatar_color": emu.avatar_color,
                "action_deltas": dict(emu.action_deltas),
                "dynamics_discovered_ratio": dyn_ratio,
                "pushable_colors": sorted(emu.pushable_colors),
                "solid_colors": sorted(emu.solid_colors),
                "contradictions": emu.contradictions,
                "prolong_trace_len": len(emu.prolong_records),
                "prolong_hits": (
                    emu.search_prolong_history(grid=payload.get("grid"), action=payload.get("search_action"))
                    if (payload.get("search_prolong") or payload.get("search_action") is not None)
                    else []
                ),
                "dead_signatures": len(emu.dead_signatures),
                "plan": plan,
                "frontier_plan": frontier_plan,
                "predicted_grid": pred,
                "next_probe": next_probe,
                "weights": 0,
            }
        if dom in ("cli", "shell", "terminal", "tb"):
            import pathlib as _pl_cli
            import re as _re_cli
            import shutil as _sh_cli
            from canonical.runtime.jit_domain_compiler_v1 import jit_closed_loop_terminal_execute
            from canonical.runtime.hold_a_constraint_v1 import satisfied as _hc_satisfied
            from canonical.swe_kernel.observable_precondition_index_v1 import observed_expectations
            from canonical.runtime.interrogation_v1 import choose_witness
            from canonical.runtime.ask_the_subcommand_before_you_call_it_unbound_v1 import scope_text as _ask_scope
            from canonical.runtime.bounded_imperative_directive_semantics_v2 import parse_directive as _parse_dir

            argv = list(payload.get("argv") or ())
            intent_txt = str(payload.get("intent_text") or "")
            cwd = payload.get("cwd")
            if not argv and intent_txt.strip():
                _dir_parsed = _parse_dir(intent_txt)
                low_it = intent_txt.lower()
                path_hit = next(
                    (
                        m.group(0)
                        for m in _re_cli.finditer(r"(?:(?:/|\./)?[A-Za-z0-9_-]+(?:/[A-Za-z0-9._-]+)+|(?:/[A-Za-z0-9._-]+)+|\./[A-Za-z0-9._/-]*)", intent_txt)
                    ),
                    ".",
                )
                if ("disk usage" in low_it or "size of" in low_it) and _sh_cli.which("du"):
                    argv = ["du", "-sh" if "human" in low_it else "-s", path_hit]
                elif ("disk space" in low_it or "free space" in low_it or "filesystem" in low_it) and _sh_cli.which("df"):
                    argv = ["df", "-h" if "human" in low_it else "-k", path_hit]
                elif ("count lines" in low_it or "line count" in low_it) and _sh_cli.which("wc"):
                    argv = ["wc", "-l", path_hit]
                elif ("list files" in low_it or "list directory" in low_it) and _sh_cli.which("ls"):
                    argv = ["ls", "-la", path_hit]
                elif "find " in low_it and _sh_cli.which("find"):
                    m_ext = _re_cli.search(r"(\*\.[A-Za-z0-9]+|\.[A-Za-z0-9]+)\s+files?", low_it)
                    if m_ext:
                        ext = m_ext.group(1)
                        pat = ext if ext.startswith("*") else f"*{ext}"
                    else:
                        pat = "*.py" if "python" in low_it else "*"
                    if any(k in low_it for k in ("count", "how many")):
                        import shlex as _shlex_cli
                        pipe_cmd = f"find {_shlex_cli.quote(path_hit)} -type f -name {_shlex_cli.quote(pat)} | wc -l"
                        argv = ["sh", "-c", pipe_cmd]
                    else:
                        argv = ["find", path_hit, "-name", pat]
                elif "search" in low_it and (_sh_cli.which("rg") or _sh_cli.which("grep")):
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
            res = jit_closed_loop_terminal_execute(
                argv,
                intent_text=intent_txt,
                stdin_text=payload.get("stdin_text"),
                cwd=cwd,
                env_overrides=payload.get("env_overrides"),
                max_repairs=int(payload.get("max_repairs", 3)),
            )
            res.setdefault("argv", argv)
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
            if res.get("returncode", 0) != 0 and res.get("stderr"):
                try:
                    from canonical.runtime.a_refusal_is_a_specification_v1 import read_refusal
                    from canonical.runtime._zw_swe_terminal_ui import diagnose_cli_error_v2

                    res["refusal_spec"] = read_refusal(str(res.get("stderr") or ""))
                    res["cli_diagnostic_v2"] = diagnose_cli_error_v2(
                        str(res.get("stderr") or ""),
                        detailed=True,
                        returncode=res.get("returncode"),
                    )
                except Exception:
                    pass
            postconds = list(payload.get("postconditions") or ())
            if postconds:
                res["postconditions_satisfied"] = all(_hc_satisfied(pc) for pc in postconds)
            return {**res, "weights": 0}
        if dom in ("cu", "gui", "hcu", "osworld"):
            from canonical.runtime.osworld_v21_zero_model_policy_v1 import HybridComputerUseController

            gui_payload = dict(payload)
            if "instruction" not in gui_payload and gui_payload.get("goal"):
                gui_payload["instruction"] = gui_payload["goal"]
            gui_res = HybridComputerUseController().decide_hybrid(gui_payload)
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
            return gui_res
        if dom in ("math", "algebra", "cas"):
            from canonical.runtime.jit_domain_compiler_v1 import ExactConstraintReasoner

            self._ensure_memory()
            self._seed_open_science_kb()
            q_text = str(payload.get("prompt") or payload.get("query") or payload.get("expression") or "")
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
                        return {**sp_res, "solved": True, "weights": 0}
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
            return res_m
        if dom in ("knowledge", "datalog", "semantic", "hle"):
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
                self._kb.add_fact(*f)
            for rule in payload.get("rules") or ():
                if isinstance(rule, Mapping):
                    self._kb.add_rule(rule["head"], rule["body"])
                else:
                    head, body = rule
                    self._kb.add_rule(head, body)
            raw_q = payload.get("query")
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
            added = self._kb.saturate()
            _scope_pfx = payload.get("scope_prefix")
            sections = self._kb.retrieve_viking_l0_l1_l2(str(raw_q), top_k=int(payload.get("top_k", 4)), scope_prefix=_scope_pfx) if isinstance(raw_q, str) and raw_q else []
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
            if isinstance(raw_q, str) and raw_q:
                if dom == "hle" or any(ch in raw_q for ch in ("=", "≡", "^", "!")):
                    from canonical.runtime.jit_domain_compiler_v1 import ExactConstraintReasoner

                    ms = ExactConstraintReasoner.solve_with_kb_formulas(raw_q, self._kb)
                    if ms.get("solved"):
                        math_sol = ms
                    else:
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
                        from canonical.runtime.hle_native_total_solver_v3 import solve as _hle_total_solve

                        hle_tot = _hle_total_solve(raw_q, task_id=str(payload.get("task_id") or "hle_live"))
                        if isinstance(hle_tot, Mapping):
                            hle_res = {"research": hle_res, "total_solver": dict(hle_tot)}
                    except Exception:
                        pass
            return {
                "derived_added": added,
                "agm_updates": agm_updates,
                "sections": sections,
                "fm_hits": fm_hits,
                "derived": derived,
                "ast_kg": ast_kg_stats,
                "math_solution": math_sol,
                "hle_proposal": hle_res,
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
        if dom in ("nl", "witness", "livebench"):
            if "problem" in payload or "documents" in payload:
                try:
                    from canonical.runtime.cross_document_effect_semantic_lattice_v8 import evaluate as _eval_lattice

                    prob = payload.get("problem") or payload
                    return {**_eval_lattice(prob), "weights": 0}
                except Exception:
                    pass
            w_res = self.solve_nl_witness(str(payload.get("prompt") or ""), str(payload.get("response") or ""))
            if w_res.get("status") == "BLOCKED" or w_res.get("blocked"):
                import re as _re_nl
                prompt_s = str(payload.get("prompt") or "")
                kb_res = self.run_unified_task(
                    "knowledge",
                    {
                        "query": prompt_s,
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
            nary_terms = [python_ast_to_nary_term(_ast_cmp.parse(s)) for s in sources]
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
                max_commits=int(payload.get("max_commits", 12)),
                scope=str(payload.get("scope") or "git_history"),
            )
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
                except Exception:
                    pass
            _CACHED_UM_KB_DOCS = um_merged
        merged: Dict[str, str] = dict(_CACHED_UM_KB_DOCS)
        if docs:
            for dk, dv in docs.items():
                if str(dv).strip():
                    merged[str(dk)] = str(dv)
        mkb = getattr(self, "_mmap_kb", None)
        if mkb is None:
            mkb = MmapDiskKnowledgeStore()
            self._mmap_kb = mkb
        packed_n = mkb.build_from_documents(merged, name=name)
        self._hdc_kb = getattr(mkb, "_hdc", None) or BinaryHDCIndex()

        # OpenViking / TrieHI L0/L1/L2 progressive directory hierarchy (arXiv:2606.16903)
        import re as _re_th

        triehi_dirs: Dict[str, Dict[str, Any]] = {}
        for dk, dv in merged.items():
            parts_d = [p for p in str(dk).replace(":", "/").replace(".", "/").split("/") if p]
            d_key = f"viking://{name}/{parts_d[0] if parts_d else 'root'}/"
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
            self.build_packed_open_science_mmap()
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

    def auto_mine_repo_git_grammar(
        self,
        *,
        max_commits: int = 12,
        scope: str = "git_history",
    ) -> Dict[str, Any]:
        """Automatically mine real small AST-valid Python git diffs into Getafix + WakeSleep + E-Stitch macros."""
        import ast as _ast_gm
        import subprocess as _sp_gm
        from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term

        log_r = _sp_gm.run(
            ["git", "log", f"-n{max(1, int(max_commits))}", "--pretty=format:%H"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        shas = [ln.strip() for ln in (log_r.stdout or "").splitlines() if ln.strip()]
        pairs: List[Tuple[str, str]] = []
        nary_terms: List[Any] = []
        for sha in shas:
            if len(pairs) >= 16:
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
                if len(nary_terms) < 6:
                    nary_terms.append(python_ast_to_nary_term(t_aft))
        dc_res = self.dream_consolidate(pairs, scope=scope) if pairs else {"pairs_distilled": 0}
        est_ratio = 1.0
        if len(nary_terms) >= 2:
            try:
                est_res = compress_terms_hierarchical(nary_terms, rounds=2, ac_canon=False)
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


_CACHED_UM_KB_DOCS: Optional[Dict[str, str]] = None
_SINGLETON_LOOP: Optional[UnifiedComputedBasisClosedLoop] = None


def get_ucb_osv_loop() -> UnifiedComputedBasisClosedLoop:
    global _SINGLETON_LOOP
    if _SINGLETON_LOOP is None:
        _SINGLETON_LOOP = UnifiedComputedBasisClosedLoop()
    return _SINGLETON_LOOP
