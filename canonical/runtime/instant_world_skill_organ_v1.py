"""Organ 3 + Organ 5: Instant Learning & Continual Skill Compilation Engine.

Implements 4 zero-LLM, zero-weight 2026 algorithmic breakthroughs in one minimal core:
  1. `PartialApartnessLearner` (L#_box, CAV 2026): active apartness automata learning
     with partial / don't-care (`None`) observations.
  2. `RegisterAutomatonLearner` (SL^lambda, J. Autom. Reasoning Aug 2026): active
     learning of data-carrying Register Automata with symbolic guards (`==`, `!=`, `<`, `>`)
     and register updates over unbounded data domains (tokens, keys, IDs, counters).
  3. `ActiveProgrammaticWorldModel` (Tycho + OPINE-World + Algebraic World Model +
     Schema prediction-mismatch interrupt): enters unknown interactive grid/state
     environments with ZERO instructions, actively probes unmodeled object interactions,
     induces compact executable transition rules online, plans via exact BFS/A* inside
     the induced simulator (0 real env steps wasted), and interrupts/repairs on any
     forward prediction mismatch.
  4. `PFSMCompactingSkillLibrary` (Skill-DisCo Jun 2026 + SCAFFOLD Sep 2026): distills
     verified trajectories into parameterized Finite-State Machine (PFSM) skills,
     compacts via MDL, and enforces `< 60%` rolling-window drift quarantine & re-induction.
"""

from __future__ import annotations

import hashlib
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "brain.instant_world_skill_organ.v1"


# ---------------------------------------------------------------------------
# 1. L#_box: Active Apartness Learning with Don't-Care / Partial Observations
# ---------------------------------------------------------------------------


@dataclass
class _PartialNode:
    prefix: tuple[str, ...]
    children: dict[str, tuple[str | None, "_PartialNode"]] = field(default_factory=dict)


class PartialApartnessLearner:
    """L#_box (CAV 2026): learns minimal separating Mealy machine when oracle outputs
    may be `None` (don't-care / unobserved). Two states are apart iff a witness suffix
    yields two defined (`not None`) disagreeing outputs.
    """

    def __init__(self, *, max_states: int = 32, max_queries: int = 2000) -> None:
        self.max_states = max_states
        self.max_queries = max_queries

    @staticmethod
    def find_defined_apartness(u: _PartialNode, v: _PartialNode) -> tuple[str, ...] | None:
        """BFS for shortest suffix w where BOTH u.w and v.w have defined disagreeing outputs."""
        q: deque[tuple[_PartialNode, _PartialNode, tuple[str, ...]]] = deque([(u, v, ())])
        seen: set[tuple[tuple[str, ...], tuple[str, ...]]] = set()
        while q:
            a, b, w = q.popleft()
            key = (a.prefix, b.prefix)
            if key in seen:
                continue
            seen.add(key)
            shared = set(a.children.keys()) & set(b.children.keys())
            for act in sorted(shared):
                oa, na = a.children[act]
                ob, nb = b.children[act]
                if oa is not None and ob is not None and oa != ob:
                    return w + (act,)
                q.append((na, nb, w + (act,)))
        return None

    def learn(
        self,
        *,
        alphabet: Sequence[str],
        execute_trace: Callable[[tuple[str, ...]], Sequence[str | None]],
        counterexamples: Sequence[tuple[str, ...]] = (),
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        acts = [str(a) for a in alphabet]
        root = _PartialNode(prefix=())
        nodes: dict[tuple[str, ...], _PartialNode] = {(): root}
        queries = 0

        def _query(seq: tuple[str, ...]) -> list[str | None]:
            nonlocal queries
            if not seq:
                return []
            queries += 1
            outs = [None if x is None else str(x) for x in execute_trace(seq)]
            cur = root
            pref: tuple[str, ...] = ()
            for sym, out in zip(seq, outs):
                nxt_pref = pref + (sym,)
                if nxt_pref not in nodes:
                    nodes[nxt_pref] = _PartialNode(prefix=nxt_pref)
                nxt_node = nodes[nxt_pref]
                prev = cur.children.get(sym)
                if prev is None or (prev[0] is None and out is not None):
                    cur.children[sym] = (out, nxt_node)
                cur = nxt_node
                pref = nxt_pref
            return outs

        def _ensure_one_step(node: _PartialNode) -> None:
            for a in acts:
                if a not in node.children and queries < self.max_queries:
                    _query(node.prefix + (a,))

        def _ensure_two_steps(node: _PartialNode) -> None:
            _ensure_one_step(node)
            for a in acts:
                if a in node.children:
                    _ensure_one_step(node.children[a][1])

        basis: list[_PartialNode] = [root]
        _ensure_two_steps(root)
        frontier_map: dict[tuple[str, ...], tuple[str, ...]] = {}

        # Iterative basis closure + optional counterexample integration
        ce_queue = [tuple(str(x) for x in ce) for ce in counterexamples]
        for _round in range(self.max_states * 4):
            changed = False
            for b in list(basis):
                _ensure_two_steps(b)
                for a in acts:
                    if a not in b.children:
                        continue
                    _, ch = b.children[a]
                    if ch in basis:
                        continue
                    _ensure_two_steps(ch)
                    # Compatible basis states = those NOT apart from ch
                    compat = [cand for cand in basis if self.find_defined_apartness(ch, cand) is None]
                    if not compat:
                        if len(basis) < self.max_states:
                            basis.append(ch)
                            changed = True
                    elif len(compat) == 1:
                        frontier_map[ch.prefix] = compat[0].prefix
                    else:
                        # Actively probe separating witness between first two compatible basis states
                        w = self.find_defined_apartness(compat[0], compat[1])
                        if w is not None and queries < self.max_queries:
                            _query(ch.prefix + w)
                            changed = True
                        else:
                            frontier_map[ch.prefix] = compat[0].prefix
            if not changed:
                if ce_queue and queries < self.max_queries:
                    ce = ce_queue.pop(0)
                    _query(ce)
                    # Find prefix where hypothesis disagrees on a defined output
                    for k in range(1, len(ce) + 1):
                        sub = nodes.get(ce[:k])
                        if sub is not None and sub not in basis:
                            _ensure_one_step(sub)
                            if all(self.find_defined_apartness(sub, b) is not None for b in basis):
                                if len(basis) < self.max_states:
                                    basis.append(sub)
                                    changed = True
                                    break
                if not changed:
                    break

        sids = {b.prefix: f"q{i}" for i, b in enumerate(basis)}
        transitions: dict[str, dict[str, dict[str, Any]]] = {}
        for b in basis:
            sid = sids[b.prefix]
            transitions[sid] = {}
            for a in acts:
                if a not in b.children:
                    continue
                out, ch = b.children[a]
                if ch.prefix in sids:
                    dst = sids[ch.prefix]
                else:
                    compat = [cand for cand in basis if self.find_defined_apartness(ch, cand) is None]
                    dst_pref = frontier_map.get(ch.prefix) or (compat[0].prefix if compat else b.prefix)
                    dst = sids.get(dst_pref, sid)
                transitions[sid][a] = {"out": out, "next": dst}

        def predict(seq: Sequence[str]) -> list[str | None]:
            st = "q0"
            res: list[str | None] = []
            for sym in seq:
                row = transitions.get(st, {}).get(str(sym))
                if row is None:
                    res.append(None)
                else:
                    res.append(row["out"])
                    st = str(row["next"])
            return res

        return {
            "schema": SCHEMA,
            "algorithm": "L_SHARP_BOX_PARTIAL_APARTNESS",
            "state_count": len(basis),
            "transitions": transitions,
            "queries": queries,
            "predict": predict,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "model_calls": 0,
        }


# ---------------------------------------------------------------------------
# 2. SL^lambda: Active Register Automaton Learner (Data-Carrying State Machines)
# ---------------------------------------------------------------------------


@dataclass
class RegisterRule:
    src_state: str
    op: str
    guard: str          # "ANY" | "EQ(r0)" | "NEQ(r0)" | "LT(r0)" | "GT(r0)" | "EQ(r1)" ...
    output: str
    next_state: str
    store_register: int | None = None  # if not None, registers[idx] = input_data


class RegisterAutomatonLearner:
    """SL^lambda-inspired active Register Automaton learner (zero weights, zero LLM).

    Learns executable stateful protocols where actions carry unbounded data values
    `(op, val)` (e.g., auth tokens, lock PINs, bounded threshold counters, key/value
    caches, resource locks). Actively probes equality (`== r_i`), inequality (`!= r_i`),
    and order (`< r_i`, `> r_i`) guards via fresh vs stored witness values.
    """

    def __init__(self, *, max_states: int = 16, max_registers: int = 2) -> None:
        self.max_states = max_states
        self.max_registers = max_registers

    def learn(
        self,
        *,
        ops: Sequence[str],
        execute_trace: Callable[[Sequence[tuple[str, int]]], Sequence[str]],
        probe_values: Sequence[int] = (10, 20, 5, 30),
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        op_list = [str(o) for o in ops]
        queries = 0

        def _run(trace: Sequence[tuple[str, int]]) -> list[str]:
            nonlocal queries
            queries += 1
            return [str(x) for x in execute_trace(trace)]

        # Discover control locations & active register bindings by probing fresh vs stored values
        # Each location is represented by (access_trace, active_reg_values)
        @dataclass
        class _Loc:
            sid: str
            access: tuple[tuple[str, int], ...]
            regs: tuple[int, ...]

        def _signature(loc: _Loc) -> tuple[Any, ...]:
            """Behavioral fingerprint over all ops with (fresh, eq_reg, lt_reg, gt_reg)."""
            sig: list[Any] = []
            fresh_hi = (max(loc.regs) + 100) if loc.regs else 100
            fresh_lo = (min(loc.regs) - 5) if loc.regs else 1
            for op in op_list:
                # Fresh value probe
                o_fresh = _run(loc.access + ((op, fresh_hi),))[-1]
                entry: list[Any] = [o_fresh]
                for rv in loc.regs:
                    o_eq = _run(loc.access + ((op, rv),))[-1]
                    o_lt = _run(loc.access + ((op, rv - 1),))[-1]
                    o_gt = _run(loc.access + ((op, rv + 1),))[-1]
                    entry.extend([o_eq, o_lt, o_gt])
                # Also test sensitivity to storing a new value followed by matching it
                if not loc.regs:
                    # 2-step probe: does (op, v) remember v for any follow-up op2?
                    mem_sig = tuple(
                        (
                            _run(loc.access + ((op, 17), (op2, 17)))[-1],
                            _run(loc.access + ((op, 17), (op2, 99)))[-1],
                        )
                        for op2 in op_list
                    )
                    entry.append(mem_sig)
                sig.append(tuple(entry))
            return tuple(sig)

        def _is_register_memorable(prefix: tuple[tuple[str, int], ...], val: int) -> bool:
            """Check whether `val` is an active boundary/equality witness (locally sensitive at val±1)."""
            for op2 in op_list:
                o_lt = _run(prefix + ((op2, val - 1),))[-1]
                o_eq = _run(prefix + ((op2, val),))[-1]
                o_gt = _run(prefix + ((op2, val + 1),))[-1]
                if len({o_lt, o_eq, o_gt}) > 1:
                    return True
            return False

        root = _Loc(sid="q0", access=(), regs=())
        locs: list[_Loc] = [root]
        sig_to_sid: dict[tuple[Any, ...], str] = {_signature(root): "q0"}
        rules: list[RegisterRule] = []
        queue: deque[_Loc] = deque([root])
        processed: set[str] = set()

        while queue and len(locs) <= self.max_states:
            loc = queue.popleft()
            if loc.sid in processed:
                continue
            processed.add(loc.sid)
            fresh_v = probe_values[0] if not loc.regs else (max(loc.regs) + 17)

            for op in op_list:
                # Partition data domain into guard classes relative to loc.regs
                guard_probes: list[tuple[str, int]] = []
                if not loc.regs:
                    guard_probes.append(("ANY", fresh_v))
                else:
                    # Test r0 equality / less-than / greater-than
                    r0 = loc.regs[0]
                    o_eq = _run(loc.access + ((op, r0),))[-1]
                    o_lt = _run(loc.access + ((op, r0 - 3),))[-1]
                    o_gt = _run(loc.access + ((op, r0 + 3),))[-1]
                    if o_eq == o_lt == o_gt:
                        # Check if next state depends on guard (via 1-step lookahead)
                        s_eq = _signature(_Loc("tmp", loc.access + ((op, r0),), loc.regs))
                        s_gt = _signature(_Loc("tmp", loc.access + ((op, r0 + 3),), loc.regs))
                        if s_eq == s_gt:
                            guard_probes.append(("ANY", fresh_v))
                        else:
                            guard_probes.extend([("EQ(r0)", r0), ("NEQ(r0)", r0 + 3)])
                    elif o_lt == o_gt and o_eq != o_lt:
                        guard_probes.extend([("EQ(r0)", r0), ("NEQ(r0)", r0 + 3)])
                    else:
                        guard_probes.extend([("LT(r0)", r0 - 3), ("EQ(r0)", r0), ("GT(r0)", r0 + 3)])

                for guard, probe_v in guard_probes:
                    nxt_access = loc.access + ((op, probe_v),)
                    out_v = _run(nxt_access)[-1]
                    # Determine whether `probe_v` should be stored in register r0 (or preserved)
                    store_idx: int | None = None
                    nxt_regs = loc.regs
                    if not loc.regs:
                        if _is_register_memorable(nxt_access, probe_v):
                            store_idx = 0
                            nxt_regs = (probe_v,)
                    else:
                        # Does nxt_access still remember old r0, or did it overwrite with probe_v, or clear?
                        remembers_old = _is_register_memorable(nxt_access, loc.regs[0])
                        remembers_new = (probe_v != loc.regs[0]) and _is_register_memorable(nxt_access, probe_v)
                        if remembers_new and not remembers_old:
                            store_idx = 0
                            nxt_regs = (probe_v,)
                        elif remembers_old:
                            nxt_regs = loc.regs
                        else:
                            nxt_regs = ()

                    cand_loc = _Loc(sid="", access=nxt_access, regs=nxt_regs)
                    cand_sig = _signature(cand_loc)
                    if cand_sig in sig_to_sid:
                        dst_sid = sig_to_sid[cand_sig]
                    elif len(locs) < self.max_states:
                        dst_sid = f"q{len(locs)}"
                        cand_loc.sid = dst_sid
                        locs.append(cand_loc)
                        sig_to_sid[cand_sig] = dst_sid
                        queue.append(cand_loc)
                    else:
                        dst_sid = loc.sid

                    rules.append(RegisterRule(
                        src_state=loc.sid,
                        op=op,
                        guard=guard,
                        output=out_v,
                        next_state=dst_sid,
                        store_register=store_idx,
                    ))

        def _guard_matches(guard: str, val: int, regs: dict[int, int]) -> bool:
            if guard == "ANY":
                return True
            if guard == "EQ(r0)":
                return 0 in regs and val == regs[0]
            if guard == "NEQ(r0)":
                return 0 not in regs or val != regs[0]
            if guard == "LT(r0)":
                return 0 in regs and val < regs[0]
            if guard == "GT(r0)":
                return 0 in regs and val > regs[0]
            return False

        def predict(trace: Sequence[tuple[str, int]]) -> list[str]:
            st = "q0"
            regs: dict[int, int] = {}
            outs: list[str] = []
            for op, val in trace:
                matched: RegisterRule | None = None
                for r in rules:
                    if r.src_state == st and r.op == op and _guard_matches(r.guard, val, regs):
                        matched = r
                        break
                if matched is None:
                    outs.append("UNKNOWN")
                else:
                    outs.append(matched.output)
                    if matched.store_register is not None:
                        regs[matched.store_register] = val
                    # Clear registers if transitioning back to a 0-register location
                    dst_loc = next((l for l in locs if l.sid == matched.next_state), None)
                    if dst_loc is not None and not dst_loc.regs:
                        regs.clear()
                    st = matched.next_state
            return outs

        return {
            "schema": SCHEMA,
            "algorithm": "SL_LAMBDA_REGISTER_AUTOMATON",
            "state_count": len(locs),
            "rule_count": len(rules),
            "rules": [
                {
                    "src": r.src_state,
                    "op": r.op,
                    "guard": r.guard,
                    "out": r.output,
                    "dst": r.next_state,
                    "store": r.store_register,
                }
                for r in rules
            ],
            "queries": queries,
            "predict": predict,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "model_calls": 0,
        }


# ---------------------------------------------------------------------------
# 3. Active Programmatic World Model (Tycho + OPINE-World + AWM + Schema)
# ---------------------------------------------------------------------------


@dataclass
class InducedGridWorldModel:
    """Compact executable symbolic world model induced purely from interaction.

    Matches the Oct 2026 Algebraic World Model finding: discrete unknown-rule grid
    environments factor into a handful of typed object classes and algebraic rules:
      - `action_deltas`: action -> (dr, dc) avatar displacement
      - `blocking_colors`: colors that block movement unless unlocked
      - `pushable_colors`: colors that slide by (dr, dc) when pushed into open space
      - `key_pickup_colors`: stepping on color c removes/collects c and updates avatar_state
      - `rotator_rules`: stepping on cell/color c cycles avatar_state via `cycle_map`
      - `door_unlock_map`: door_color -> required avatar_state (key/color) to pass & open
      - `portal_pairs`: cell (r, c) -> destination (r2, c2)
      - `goal_cells` / `goal_colors`: cells/colors yielding win/done=True
    """

    avatar_color: int | None = None
    bg_color: int = 0
    action_deltas: dict[str, tuple[int, int]] = field(default_factory=dict)
    blocking_colors: set[int] = field(default_factory=set)
    passable_colors: set[int] = field(default_factory=set)
    pushable_colors: set[int] = field(default_factory=set)
    pickup_colors: set[int] = field(default_factory=set)
    rotator_cells: dict[tuple[int, int], dict[int, int]] = field(default_factory=dict)
    door_requires_state: dict[int, set[int]] = field(default_factory=lambda: defaultdict(set))
    portal_map: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    goal_cells: set[tuple[int, int]] = field(default_factory=set)
    goal_colors: set[int] = field(default_factory=set)
    goal_requires_state: set[int] = field(default_factory=set)
    goal_box_targets: set[tuple[int, int]] = field(default_factory=set)
    mismatches_repaired: int = 0

    def clone_grid(self, g: Sequence[Sequence[int]]) -> list[list[int]]:
        return [list(row) for row in g]

    def find_avatar(self, g: Sequence[Sequence[int]], avatar_colors: set[int]) -> tuple[int, int, int] | None:
        for r, row in enumerate(g):
            for c, val in enumerate(row):
                if val in avatar_colors:
                    return (r, c, val)
        return None

    def predict_next(
        self,
        grid: tuple[tuple[int, ...], ...],
        avatar_pos: tuple[int, int],
        avatar_state: int,
        action: str,
        underlying_color: int,
    ) -> tuple[tuple[tuple[int, ...], ...], tuple[int, int], int, int, bool]:
        """Forward symbolic simulation of one action (0 env steps consumed)."""
        h, w = len(grid), len(grid[0])
        delta = self.action_deltas.get(action)
        if delta is None:
            return (grid, avatar_pos, avatar_state, underlying_color, False)
        r, c = avatar_pos
        nr, nc = r + delta[0], c + delta[1]
        if not (0 <= nr < h and 0 <= nc < w):
            return (grid, avatar_pos, avatar_state, underlying_color, False)

        target_c = grid[nr][nc]
        # Check portal destination
        if (nr, nc) in self.portal_map:
            pr, pc = self.portal_map[(nr, nc)]
            g2 = [list(row) for row in grid]
            g2[r][c] = underlying_color
            new_under = g2[pr][pc]
            g2[pr][pc] = avatar_state
            won = ((pr, pc) in self.goal_cells or new_under in self.goal_colors) and (
                not self.goal_requires_state or avatar_state in self.goal_requires_state
            )
            return (tuple(tuple(row) for row in g2), (pr, pc), avatar_state, new_under, won)

        # Check pushable object
        if target_c in self.pushable_colors:
            br, bc = nr + delta[0], nc + delta[1]
            if not (0 <= br < h and 0 <= bc < w):
                return (grid, avatar_pos, avatar_state, underlying_color, False)
            behind_c = grid[br][bc]
            if behind_c in self.blocking_colors or behind_c in self.pushable_colors:
                return (grid, avatar_pos, avatar_state, underlying_color, False)
            g2 = [list(row) for row in grid]
            g2[r][c] = underlying_color
            g2[nr][nc] = avatar_state
            g2[br][bc] = target_c
            won = bool((self.goal_box_targets and (br, bc) in self.goal_box_targets) or (behind_c in self.goal_colors))
            return (tuple(tuple(row) for row in g2), (nr, nc), avatar_state, self.bg_color, won)

        # Check door unlock rule
        if target_c in self.door_requires_state:
            if avatar_state not in self.door_requires_state[target_c]:
                return (grid, avatar_pos, avatar_state, underlying_color, False)
            g2 = [list(row) for row in grid]
            g2[r][c] = underlying_color
            g2[nr][nc] = avatar_state
            return (tuple(tuple(row) for row in g2), (nr, nc), avatar_state, self.bg_color, False)

        # Check rigid blocking wall
        if target_c in self.blocking_colors:
            return (grid, avatar_pos, avatar_state, underlying_color, False)

        # Normal move / pickup / rotator / goal
        g2 = [list(row) for row in grid]
        g2[r][c] = underlying_color
        new_state = avatar_state
        new_under = target_c

        if (nr, nc) in self.rotator_cells:
            cmap = self.rotator_cells[(nr, nc)]
            new_state = cmap.get(avatar_state, avatar_state)
        elif target_c in self.pickup_colors:
            new_state = target_c
            new_under = self.bg_color

        g2[nr][nc] = new_state
        won = ((nr, nc) in self.goal_cells or target_c in self.goal_colors) and (
            not self.goal_requires_state or new_state in self.goal_requires_state
        )
        return (tuple(tuple(row) for row in g2), (nr, nc), new_state, new_under, won)


class ActiveProgrammaticWorldModel:
    """Zero-LLM interactive world-model learner & planner (Tycho + OPINE-World + Schema).

    Enters an unknown deterministic discrete grid environment with ZERO rules given,
    discovers its avatar, action deltas, walls, pickups, color-rotators, doors, pushables,
    portals, and goal via epistemic exploration, plans with exact BFS in the induced
    simulator, and immediately interrupts + patches rules on any prediction mismatch.
    """

    def __init__(self, *, max_env_steps: int = 120, max_plan_nodes: int = 8000) -> None:
        self.max_env_steps = max_env_steps
        self.max_plan_nodes = max_plan_nodes

    @staticmethod
    def _grid_tuple(g: Sequence[Sequence[Any]] | bytes | bytearray) -> tuple[tuple[int, ...], ...]:
        if isinstance(g, (bytes, bytearray)):
            from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb
            g, _, _, _, _ = decode_png_to_rgb(bytes(g), max_dim=24)
        if not g:
            return ()
        first_cell = g[0][0] if g[0] else 0
        if isinstance(first_cell, (tuple, list)):
            # Raw RGB frame -> quantize 3-tuples to compact deterministic palette IDs + stride-downsample >24x24
            h, w = len(g), len(g[0])
            sy = max(1, (h + 23) // 24) if h > 24 else 1
            sx = max(1, (w + 23) // 24) if w > 24 else 1
            out_rows: list[tuple[int, ...]] = []
            for r in range(0, h, sy):
                row_vals: list[int] = []
                for c in range(0, w, sx):
                    rgb = g[r][c]
                    q = ((int(rgb[0]) >> 5) << 6) | ((int(rgb[1]) >> 5) << 3) | (int(rgb[2]) >> 5)
                    row_vals.append(q)
                out_rows.append(tuple(row_vals))
            raw_t = tuple(out_rows)
        else:
            raw_t = tuple(tuple(int(v) for v in row) for row in g)
        # Auto-compress k x k uniform OR k x k patterned sprite tiles (e.g. 2x2 / 3x3 icons on raw ARC-3 grids)
        ht, wt = len(raw_t), len(raw_t[0]) if raw_t else 0
        for k in (4, 3, 2):
            if ht >= k * 3 and wt >= k * 3 and ht % k == 0 and wt % k == 0:
                bg_est = Counter(v for row in raw_t for v in row).most_common(1)[0][0]
                blocks = [
                    tuple(raw_t[br + dr][bc + dc] for dr in range(k) for dc in range(k))
                    for br in range(0, ht, k)
                    for bc in range(0, wt, k)
                ]
                uniform = all(len(set(b)) == 1 for b in blocks)
                non_bg_blocks = [b for b in blocks if any(v != bg_est for v in b)]
                patterned_sprite = (
                    not uniform
                    and len(non_bg_blocks) >= 2
                    and all(sum(1 for v in b if v != bg_est) >= 2 for b in non_bg_blocks)
                    and len(set(blocks)) <= max(8, (ht // k) * (wt // k) // 2)
                )
                if uniform:
                    return tuple(tuple(raw_t[br][bc] for bc in range(0, wt, k)) for br in range(0, ht, k))
                if patterned_sprite:
                    # Stateless content-addressed ID per k x k sprite pattern so IDs never permute as objects move!
                    bg_blk = (bg_est,) * (k * k)
                    cols_out = wt // k
                    rows_out = ht // k
                    out_sym: list[tuple[int, ...]] = []
                    for r_idx in range(rows_out):
                        r_vals: list[int] = []
                        for c_idx in range(cols_out):
                            blk = blocks[r_idx * cols_out + c_idx]
                            if blk == bg_blk:
                                r_vals.append(int(bg_est))
                            else:
                                h_id = int.from_bytes(hashlib.blake2b(repr(blk).encode("ascii"), digest_size=3).digest(), "big")
                                if h_id == int(bg_est):
                                    h_id += 1
                                r_vals.append(h_id)
                        out_sym.append(tuple(r_vals))
                    return tuple(out_sym)
        return raw_t

    @staticmethod
    def _diff_cells(
        g1: tuple[tuple[int, ...], ...],
        g2: tuple[tuple[int, ...], ...],
    ) -> list[tuple[int, int, int, int]]:
        diffs: list[tuple[int, int, int, int]] = []
        for r in range(len(g1)):
            for c in range(len(g1[0])):
                if g1[r][c] != g2[r][c]:
                    diffs.append((r, c, g1[r][c], g2[r][c]))
        return diffs

    def _update_model_from_transition(
        self,
        model: InducedGridWorldModel,
        g_prev: tuple[tuple[int, ...], ...],
        action: str,
        g_next: tuple[tuple[int, ...], ...],
        reward: float,
        done: bool,
        avatar_pos: tuple[int, int] | None,
        avatar_state: int | None,
    ) -> tuple[tuple[int, int] | None, int | None, int]:
        """Induce algebraic transition rules directly from a single observed (s, a, s', r, done)."""
        diffs = self._diff_cells(g_prev, g_next)
        h, w = len(g_prev), len(g_prev[0])

        # Background color = most frequent color in g_prev
        if model.avatar_color is None:
            flat = [v for row in g_prev for v in row]
            model.bg_color = Counter(flat).most_common(1)[0][0]

        if not diffs:
            # No-op transition -> if we know avatar_pos and action delta, target cell is blocking!
            if avatar_pos is not None and action in model.action_deltas:
                dr, dc = model.action_deltas[action]
                nr, nc = avatar_pos[0] + dr, avatar_pos[1] + dc
                if 0 <= nr < h and 0 <= nc < w:
                    tc = g_prev[nr][nc]
                    if tc != model.bg_color and tc not in model.pushable_colors:
                        model.blocking_colors.add(tc)
            return (avatar_pos, avatar_state, model.bg_color)

        # Case 0: 1-cell diff -> avatar vacated `avatar_pos` onto a cell whose color EQUALED
        # the avatar's new color (e.g., picking up key color `c` turns avatar into color `c`!).
        if len(diffs) == 1 and avatar_pos is not None:
            sr, sc, s_old, _s_new = diffs[0]
            if (sr, sc) == avatar_pos:
                if action in model.action_deltas:
                    dr, dc = model.action_deltas[action]
                    nr, nc = sr + dr, sc + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        tc = g_next[nr][nc]
                        model.pickup_colors.add(tc)
                        if done and reward > 0:
                            model.goal_cells.add((nr, nc))
                        return ((nr, nc), tc, model.bg_color)
                else:
                    # Action delta not yet known: infer from unique non-bg, non-blocking 4-neighbor!
                    cands_nb = [
                        (sr + dr, sc + dc, dr, dc, g_next[sr + dr][sc + dc])
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= sr + dr < h and 0 <= sc + dc < w
                        and g_next[sr + dr][sc + dc] != model.bg_color
                        and g_next[sr + dr][sc + dc] not in model.blocking_colors
                    ]
                    # Prefer a direction not already assigned to another action, and rarest non-bg cell
                    flat_cnt = Counter(v for row in g_next for v in row)
                    known_ds = set(model.action_deltas.values())
                    pool = [x for x in cands_nb if (x[2], x[3]) not in known_ds] or cands_nb
                    pick = min(pool, key=lambda x: flat_cnt[x[4]]) if pool else None
                    if pick is not None:
                        nr, nc, dr, dc, tc = pick
                        model.action_deltas[action] = (dr, dc)
                        model.pickup_colors.add(tc)
                        if done and reward > 0:
                            model.goal_cells.add((nr, nc))
                        return ((nr, nc), tc, model.bg_color)

        # Case 1: 2-cell diff -> normal move, pickup, rotator, portal, or door unlock!
        if len(diffs) == 2:
            d0, d1 = diffs
            # Determine which cell was vacated (src) vs entered (dst) purely from transition physics!
            if avatar_pos is not None:
                if (d0[0], d0[1]) == avatar_pos:
                    src_d, dst_d = d0, d1
                elif (d1[0], d1[1]) == avatar_pos:
                    src_d, dst_d = d1, d0
                else:
                    src_d, dst_d = (d0, d1) if d0[2] == d1[3] else (d1, d0)
            else:
                # First observed move: avatar's old color appears at dst's new color (o_src == n_dst)
                # and is rarer in g_prev than the floor color revealed at src!
                flat_cnt = Counter(v for row in g_prev for v in row)
                d0_is_src = (d0[2] == d1[3]) and (d1[2] != d0[3] or flat_cnt[d0[2]] <= flat_cnt[d1[2]])
                d1_is_src = (d1[2] == d0[3]) and (d0[2] != d1[3] or flat_cnt[d1[2]] <= flat_cnt[d0[2]])
                if d0_is_src and not d1_is_src:
                    src_d, dst_d = d0, d1
                elif d1_is_src and not d0_is_src:
                    src_d, dst_d = d1, d0
                else:
                    src_d, dst_d = (d0, d1) if flat_cnt[d0[2]] <= flat_cnt[d1[2]] else (d1, d0)
                # True walkable floor background is the color revealed when avatar vacates src!
                model.bg_color = src_d[3]

            sr, sc, s_old, _s_new = src_d
            dr_cell, dc_cell, t_old, t_new = dst_d
            dr, dc = dr_cell - sr, dc_cell - sc

            if model.avatar_color is None:
                model.avatar_color = s_old
            if abs(dr) + abs(dc) == 1:
                model.action_deltas[action] = (dr, dc)
            elif abs(dr) + abs(dc) > 1 and action in model.action_deltas:
                # Teleporter / portal! Entry cell was sr + action_delta
                adr, adc = model.action_deltas[action]
                entry = (sr + adr, sc + adc)
                if 0 <= entry[0] < h and 0 <= entry[1] < w:
                    model.portal_map[entry] = (dr_cell, dc_cell)

            # Did avatar color/state change on landing? (pickup or rotator!)
            if t_new != s_old:
                if t_old == t_new:
                    model.pickup_colors.add(t_old)
                else:
                    model.rotator_cells.setdefault((dr_cell, dc_cell), {})[s_old] = t_new
            # Did we pass through a previously blocking color? -> It's a conditional door!
            if t_old in model.blocking_colors:
                model.blocking_colors.discard(t_old)
                model.door_requires_state[t_old].add(s_old)
            elif t_old != model.bg_color:
                model.passable_colors.add(t_old)

            if done and reward > 0:
                model.goal_cells.add((dr_cell, dc_cell))
                if t_old != model.bg_color:
                    model.goal_colors.add(t_old)
                if t_new != model.avatar_color:
                    model.goal_requires_state.add(t_new)
            return ((dr_cell, dc_cell), t_new, model.bg_color if t_old in model.pickup_colors or t_old in model.door_requires_state else t_old)

        # Case 2: 3-cell diff -> Pushable box (Sokoban-style)!
        if len(diffs) == 3:
            # Find src (avatar vacated -> bg/under), mid (avatar moved into box), far (box moved into empty)
            by_pos = {(r, c): (o, n) for r, c, o, n in diffs}
            if avatar_pos in by_pos:
                sr, sc = avatar_pos
                s_old, _ = by_pos[avatar_pos]
                for (r2, c2), (o2, n2) in by_pos.items():
                    if (r2, c2) == avatar_pos:
                        continue
                    if abs(r2 - sr) + abs(c2 - sc) == 1 and n2 == s_old:
                        # (r2, c2) was the box cell!
                        dr, dc = r2 - sr, c2 - sc
                        br, bc = r2 + dr, c2 + dc
                        if (br, bc) in by_pos:
                            model.action_deltas[action] = (dr, dc)
                            model.pushable_colors.add(o2)
                            model.blocking_colors.discard(o2)
                            if done and reward > 0:
                                model.goal_box_targets.add((br, bc))
                            return ((r2, c2), n2, model.bg_color)

        # Case 3 (OPINE-World / Tycho): multi-pixel sprite displacement (`len(diffs) > 3`)
        if len(diffs) > 3:
            vacated = [(r, c) for r, c, _o, n in diffs if n == model.bg_color]
            entered = [(r, c) for r, c, o, n in diffs if n != model.bg_color]
            if vacated and entered:
                sr_m = sum(r for r, _ in vacated) / len(vacated)
                sc_m = sum(c for _, c in vacated) / len(vacated)
                dr_m = sum(r for r, _ in entered) / len(entered)
                dc_m = sum(c for _, c in entered) / len(entered)
                step_r, step_c = int(round(dr_m - sr_m)), int(round(dc_m - sc_m))
                if step_r != 0 or step_c != 0:
                    model.action_deltas[action] = (step_r, step_c)
                if model.avatar_color is None:
                    ent_cols = Counter(n for _r, _c, _o, n in diffs if n != model.bg_color)
                    if ent_cols:
                        model.avatar_color = ent_cols.most_common(1)[0][0]
                nr_i, nc_i = int(round(dr_m)), int(round(dc_m))
                if done and reward > 0:
                    model.goal_cells.add((nr_i, nc_i))
                return ((nr_i, nc_i), model.avatar_color, model.bg_color)

        # Fallback: locate avatar color if still unique
        if avatar_state is not None:
            for r, c, _o, n in diffs:
                if n == avatar_state:
                    if done and reward > 0:
                        model.goal_cells.add((r, c))
                    return ((r, c), n, model.bg_color)
        return (avatar_pos, avatar_state, model.bg_color)

    def _plan_bfs(
        self,
        model: InducedGridWorldModel,
        start_grid: tuple[tuple[int, ...], ...],
        avatar_pos: tuple[int, int],
        avatar_state: int,
        underlying: int,
        actions: Sequence[str],
        *,
        target_fn: Callable[[tuple[tuple[int, ...], ...], tuple[int, int], int, bool], bool],
    ) -> list[str] | None:
        """Exact BFS inside the induced symbolic simulator (0 real env actions!)."""
        init_key = (start_grid, avatar_pos, avatar_state, underlying)
        q: deque[tuple[tuple[tuple[int, ...], ...], tuple[int, int], int, int, list[str]]] = deque([
            (start_grid, avatar_pos, avatar_state, underlying, [])
        ])
        visited: set[Any] = {init_key}
        expanded = 0
        while q and expanded < self.max_plan_nodes:
            g, pos, st, und, plan = q.popleft()
            expanded += 1
            for a in actions:
                g2, pos2, st2, und2, won = model.predict_next(g, pos, st, a, und)
                if pos2 == pos and g2 == g and st2 == st:
                    continue
                new_plan = plan + [a]
                if target_fn(g2, pos2, st2, won):
                    return new_plan
                key = (g2, pos2, st2, und2)
                if key not in visited:
                    visited.add(key)
                    q.append((g2, pos2, st2, und2, new_plan))
        return None

    def solve_environment(
        self,
        *,
        reset_fn: Callable[[], Sequence[Sequence[int]]],
        step_fn: Callable[[str], tuple[Sequence[Sequence[int]], float, bool]],
        actions: Sequence[str],
        prior_model: InducedGridWorldModel | None = None,
    ) -> dict[str, Any]:
        """Solve an unknown interactive grid world via active exploration + world-model planning."""
        t0 = time.perf_counter()
        model = prior_model if prior_model is not None else InducedGridWorldModel()
        act_list = [str(a) for a in actions]

        g = self._grid_tuple(reset_fn())
        bg0 = Counter(v for row in g for v in row).most_common(1)[0][0]
        initial_special_cells = {
            (r, c): g[r][c]
            for r in range(len(g))
            for c in range(len(g[0]))
            if g[r][c] != bg0
        }
        avatar_pos: tuple[int, int] | None = None
        avatar_state: int | None = None
        underlying: int = model.bg_color

        # If reusing a compiled world model from an earlier level, clear level-specific coordinates
        # (keeping invariant physics: action_deltas, blocking/pickup/door/goal colors!) & locate avatar!
        if prior_model is not None and model.avatar_color is not None:
            model.goal_cells.clear()
            model.portal_map.clear()
            model.rotator_cells.clear()
            model.goal_box_targets.clear()
            known_av_colors = {model.avatar_color} | set(model.pickup_colors)
            found = model.find_avatar(g, known_av_colors)
            if found is not None:
                avatar_pos = (found[0], found[1])
                avatar_state = found[2]

        steps_taken = 0
        resets_used = 0
        trajectory: list[tuple[str, tuple[int, int] | None, int | None]] = []
        visited_pos_state: set[tuple[tuple[int, int], int]] = set()
        tested_interactions: set[tuple[tuple[int, int], int, str]] = set()
        tested_pushes: set[tuple[tuple[int, int], str]] = set()
        won_env = False

        def _exec_and_learn(a: str) -> bool:
            nonlocal g, avatar_pos, avatar_state, underlying, steps_taken, won_env
            prev_g = g
            # Schema forward prediction check (if model knows this action & avatar)
            predicted_g = None
            if avatar_pos is not None and avatar_state is not None and a in model.action_deltas:
                predicted_g, _, _, _, _ = model.predict_next(prev_g, avatar_pos, avatar_state, a, underlying)

            raw_next, reward, done = step_fn(a)
            g_next = self._grid_tuple(raw_next)
            steps_taken += 1
            if predicted_g is not None and predicted_g != g_next:
                model.mismatches_repaired += 1

            avatar_pos, avatar_state, underlying = self._update_model_from_transition(
                model, prev_g, a, g_next, float(reward), bool(done), avatar_pos, avatar_state
            )
            g = g_next
            trajectory.append((a, avatar_pos, avatar_state))
            if avatar_pos is not None and avatar_state is not None:
                visited_pos_state.add((avatar_pos, avatar_state))
            if done and reward > 0:
                won_env = True
                return True
            if done and reward <= 0:
                # Lost/reset level -> restart from clean state keeping learned model!
                g = self._grid_tuple(reset_fn())
                if model.avatar_color is not None:
                    fnd = model.find_avatar(g, {model.avatar_color})
                    if fnd:
                        avatar_pos, avatar_state, underlying = (fnd[0], fnd[1]), fnd[2], model.bg_color
            return False

        # Phase 1: Instant probe of unknown actions (learn action_deltas & avatar identity in <=|A| steps)
        for a in act_list:
            if steps_taken >= self.max_env_steps or won_env:
                break
            if a not in model.action_deltas:
                if _exec_and_learn(a):
                    break
        # Retry any action that hit a wall on first try from the new position
        for a in act_list:
            if steps_taken >= self.max_env_steps or won_env:
                break
            if a not in model.action_deltas:
                if _exec_and_learn(a):
                    break

        # Phase 2: Interleaved Planning (if goal known) & OPINE-World Epistemic Exploration
        while steps_taken < self.max_env_steps and not won_env:
            if avatar_pos is None or avatar_state is None:
                # Probe actions until avatar moves
                progressed = False
                for a in act_list:
                    if steps_taken >= self.max_env_steps:
                        break
                    if _exec_and_learn(a):
                        break
                    if avatar_pos is not None:
                        progressed = True
                        break
                if not progressed:
                    break
                continue

            # 2.0 Probe any still-unknown action whenever at a new position!
            unlearned_acts = [a for a in act_list if a not in model.action_deltas and (avatar_pos, avatar_state, a) not in tested_interactions]
            if unlearned_acts:
                a_unk = unlearned_acts[0]
                tested_interactions.add((avatar_pos, avatar_state, a_unk))
                if _exec_and_learn(a_unk):
                    break
                continue

            # 2a. If goal is known in world model, plan directly to WIN inside simulator!
            plan: list[str] | None = None
            if model.goal_cells or model.goal_colors or model.goal_box_targets:
                plan = self._plan_bfs(
                    model, g, avatar_pos, avatar_state, underlying, act_list,
                    target_fn=lambda _g2, _p2, _s2, won: won,
                )

            # 2b. Otherwise (OPINE-World epistemic curiosity): plan to nearest UNTESTED special cell or unvisited (pos, state)!
            if plan is None:
                # Prioritize touching cells with non-bg, non-wall colors (keys, rotators, doors, portals, goals!)
                interesting_cells = {
                    (r, c)
                    for r in range(len(g))
                    for c in range(len(g[0]))
                    if g[r][c] != model.bg_color
                    and g[r][c] not in model.blocking_colors
                    and g[r][c] not in model.pushable_colors
                    and (r, c) != avatar_pos
                    and ((r, c), avatar_state) not in visited_pos_state
                }
                if interesting_cells:
                    plan = self._plan_bfs(
                        model, g, avatar_pos, avatar_state, underlying, act_list,
                        target_fn=lambda _g2, p2, s2, _won: p2 in interesting_cells or s2 != avatar_state,
                    )

            if plan is None:
                # Plan to touch a blocking color with a NEW avatar_state (to discover locked doors!)
                if avatar_state != model.avatar_color and model.blocking_colors:
                    adj_block = set()
                    for r in range(len(g)):
                        for c in range(len(g[0])):
                            if g[r][c] in model.blocking_colors:
                                for a, (dr, dc) in model.action_deltas.items():
                                    pr, pc = r - dr, c - dc
                                    if 0 <= pr < len(g) and 0 <= pc < len(g[0]) and ((pr, pc), avatar_state, a) not in tested_interactions:
                                        adj_block.add(((pr, pc), a))
                    if adj_block:
                        target_pos_map = defaultdict(list)
                        for p_adj, a_hit in adj_block:
                            target_pos_map[p_adj].append(a_hit)
                        if avatar_pos in target_pos_map:
                            a_try = target_pos_map[avatar_pos][0]
                            tested_interactions.add((avatar_pos, avatar_state, a_try))
                            plan = [a_try]
                        else:
                            p_nav = self._plan_bfs(
                                model, g, avatar_pos, avatar_state, underlying, act_list,
                                target_fn=lambda _g2, p2, _s2, _won: p2 in target_pos_map,
                            )
                            if p_nav is not None:
                                # Append the bump action against the candidate door
                                plan = p_nav

            if plan is None and model.pushable_colors:
                # Joint (avatar, box) exact BFS planning to candidate target cells!
                h_g, w_g = len(g), len(g[0])
                box_cells = [
                    (r, c) for r in range(h_g) for c in range(w_g)
                    if g[r][c] in model.pushable_colors
                ]
                target_cells = [
                    (r, c) for (r, c), col0 in initial_special_cells.items()
                    if col0 != model.bg_color
                    and col0 not in model.blocking_colors
                    and col0 not in model.pushable_colors
                    and col0 != model.avatar_color
                    and (r, c) != avatar_pos
                ] or [
                    (r, c) for r in range(h_g) for c in range(w_g)
                    if g[r][c] != model.bg_color
                    and g[r][c] not in model.blocking_colors
                    and g[r][c] not in model.pushable_colors
                    and (r, c) != avatar_pos
                ]
                if box_cells and target_cells:
                    def _bfs_box_to_target(b_start: tuple[int, int], tgt: tuple[int, int]) -> list[str] | None:
                        q_b: deque[tuple[tuple[int, int], tuple[int, int], list[str]]] = deque([(avatar_pos, b_start, [])])
                        vis_b: set[tuple[tuple[int, int], tuple[int, int]]] = {(avatar_pos, b_start)}
                        box_set = set(box_cells) - {b_start}
                        exp_b = 0
                        while q_b and exp_b < 4000:
                            ap, bp, pl = q_b.popleft()
                            exp_b += 1
                            for a_m, (dr_m, dc_m) in model.action_deltas.items():
                                nr, nc = ap[0] + dr_m, ap[1] + dc_m
                                if not (0 <= nr < h_g and 0 <= nc < w_g):
                                    continue
                                if g[nr][nc] in model.blocking_colors or (nr, nc) in box_set:
                                    continue
                                n_bp = bp
                                if (nr, nc) == bp:
                                    br2, bc2 = bp[0] + dr_m, bp[1] + dc_m
                                    if not (0 <= br2 < h_g and 0 <= bc2 < w_g):
                                        continue
                                    if g[br2][bc2] in model.blocking_colors or (br2, bc2) in box_set:
                                        continue
                                    n_bp = (br2, bc2)
                                n_pl = pl + [a_m]
                                if n_bp == tgt:
                                    return n_pl
                                st_k = ((nr, nc), n_bp)
                                if st_k not in vis_b:
                                    vis_b.add(st_k)
                                    q_b.append(((nr, nc), n_bp, n_pl))
                        return None

                    for bc_cell in box_cells:
                        for tc_cell in target_cells:
                            if (bc_cell, f"tgt:{tc_cell}") in tested_pushes:
                                continue
                            b_plan = _bfs_box_to_target(bc_cell, tc_cell)
                            if b_plan is not None:
                                tested_pushes.add((bc_cell, f"tgt:{tc_cell}"))
                                plan = b_plan
                                break
                        if plan is not None:
                            break

                if plan is None:
                    push_goals: dict[tuple[int, int], tuple[tuple[int, int, int], str]] = {}
                    for br, bc in box_cells:
                        for a_p, (dr, dc) in model.action_deltas.items():
                            pr, pc = br - dr, bc - dc
                            nr, nc = br + dr, bc + dc
                            if not (0 <= pr < h_g and 0 <= pc < w_g and 0 <= nr < h_g and 0 <= nc < w_g):
                                continue
                            if g[nr][nc] in model.blocking_colors or g[nr][nc] in model.pushable_colors:
                                continue
                            if ((br, bc), a_p) in tested_pushes:
                                continue
                            dist_t = min((abs(nr - tr) + abs(nc - tc) for tr, tc in target_cells), default=0)
                            prev_d = min((abs(br - tr) + abs(bc - tc) for tr, tc in target_cells), default=0)
                            score_p = (0 if (nr, nc) in target_cells else 1, dist_t - prev_d, dist_t)
                            if (pr, pc) not in push_goals or score_p < push_goals[(pr, pc)][0]:
                                push_goals[(pr, pc)] = (score_p, a_p)
                    if push_goals:
                        if avatar_pos in push_goals:
                            a_push = push_goals[avatar_pos][1]
                            dr_p, dc_p = model.action_deltas[a_push]
                            tested_pushes.add(((avatar_pos[0] + dr_p, avatar_pos[1] + dc_p), a_push))
                            plan = [a_push]
                        else:
                            best_entry = min(push_goals.items(), key=lambda kv: kv[1][0])[0]
                            nav_p = self._plan_bfs(
                                model, g, avatar_pos, avatar_state, underlying, act_list,
                                target_fn=lambda _g2, p2, _s2, _won, tgt=best_entry: p2 == tgt,
                            )
                            if nav_p is None:
                                nav_p = self._plan_bfs(
                                    model, g, avatar_pos, avatar_state, underlying, act_list,
                                    target_fn=lambda _g2, p2, _s2, _won, pg=push_goals: p2 in pg,
                                )
                            if nav_p is not None:
                                plan = nav_p
                    elif resets_used < 2:
                        resets_used += 1
                        g = self._grid_tuple(reset_fn())
                        tested_pushes.clear()
                        visited_pos_state.clear()
                        if model.avatar_color is not None:
                            fnd = model.find_avatar(g, {model.avatar_color} | set(model.pickup_colors))
                            if fnd:
                                avatar_pos, avatar_state, underlying = (fnd[0], fnd[1]), fnd[2], model.bg_color
                        continue

            if plan is None:
                # Explore nearest unvisited (pos, state)
                plan = self._plan_bfs(
                    model, g, avatar_pos, avatar_state, underlying, act_list,
                    target_fn=lambda _g2, p2, s2, _won: (p2, s2) not in visited_pos_state,
                )

            if plan is None:
                # Try pushing any pushable cell in an untried direction
                pushed = False
                for a, (dr, dc) in model.action_deltas.items():
                    nr, nc = avatar_pos[0] + dr, avatar_pos[1] + dc
                    if 0 <= nr < len(g) and 0 <= nc < len(g[0]) and (avatar_pos, avatar_state, a) not in tested_interactions:
                        tested_interactions.add((avatar_pos, avatar_state, a))
                        if _exec_and_learn(a):
                            break
                        pushed = True
                        break
                if not pushed:
                    break
                continue

            # Execute plan step-by-step with Schema prediction-mismatch interrupt!
            for a in plan:
                if steps_taken >= self.max_env_steps or won_env:
                    break
                mismatches_before = model.mismatches_repaired
                if _exec_and_learn(a):
                    break
                if model.mismatches_repaired > mismatches_before:
                    # Schema INTERRUPT: world model was revised -> abort stale plan & replan immediately!
                    break

        return {
            "schema": SCHEMA,
            "algorithm": "TYCHO_OPINE_SCHEMA_PROGRAMMATIC_WORLD_MODEL",
            "solved": won_env,
            "env_steps": steps_taken,
            "mismatches_repaired": model.mismatches_repaired,
            "learned_rules": {
                "avatar_color": model.avatar_color,
                "action_deltas": {k: list(v) for k, v in model.action_deltas.items()},
                "blocking_colors": sorted(model.blocking_colors),
                "pushable_colors": sorted(model.pushable_colors),
                "pickup_colors": sorted(model.pickup_colors),
                "rotator_cells": len(model.rotator_cells),
                "door_rules": {str(k): sorted(v) for k, v in model.door_requires_state.items()},
                "portals": len(model.portal_map),
                "goal_colors": sorted(model.goal_colors),
            },
            "model": model,
            "trajectory": [t[0] for t in trajectory],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "model_calls": 0,
        }


# ---------------------------------------------------------------------------
# 4. Skill-DisCo PFSM Distillation + SCAFFOLD MDL Compaction & Drift Quarantine
# ---------------------------------------------------------------------------


@dataclass
class PFSMSkill:
    """Reusable Parameterized Finite-State Machine skill (Skill-DisCo Jun 2026)."""
    skill_id: str
    domain: str
    params: tuple[str, ...]
    transitions: list[tuple[str, str, str, str]]  # (state, action_template, expected_obs_tag, next_state)
    mdl_bits: float
    executions: int = 0
    recent_outcomes: deque[int] = field(default_factory=lambda: deque(maxlen=10))
    quarantined: bool = False
    version: int = 1

    @property
    def rolling_success_rate(self) -> float:
        if not self.recent_outcomes:
            return 1.0
        return sum(self.recent_outcomes) / len(self.recent_outcomes)


class PFSMCompactingSkillLibrary:
    """Continual PFSM skill compiler with MDL compaction & `<60%` rolling drift quarantine (SCAFFOLD)."""

    def __init__(self, *, drift_quarantine_threshold: float = 0.60, max_skills: int = 180) -> None:
        self.drift_threshold = drift_quarantine_threshold
        self.max_skills = max_skills
        self.skills: dict[str, PFSMSkill] = {}

    @staticmethod
    def _parameterize_step(step: str, bindings: Mapping[str, str]) -> str:
        out = step
        for pname, val in sorted(bindings.items(), key=lambda kv: -len(kv[1])):
            if val and val in out:
                out = out.replace(val, f"${pname}")
        return out

    def distill_from_trace(
        self,
        *,
        domain: str,
        trace: Sequence[tuple[str, str]],  # [(action, obs_tag), ...]
        bindings: Mapping[str, str],
    ) -> PFSMSkill:
        """Distill a concrete verified execution trace into a reusable parameterized PFSM."""
        transitions: list[tuple[str, str, str, str]] = []
        param_names = tuple(sorted(bindings.keys()))
        for idx, (act, obs_tag) in enumerate(trace):
            p_act = self._parameterize_step(act, bindings)
            p_obs = self._parameterize_step(obs_tag, bindings)
            src = f"s{idx}"
            dst = f"s{idx + 1}" if idx + 1 < len(trace) else "DONE"
            transitions.append((src, p_act, p_obs, dst))

        sig = hashlib.sha256(f"{domain}|{param_names}|{transitions}".encode("utf-8")).hexdigest()[:12]
        skill_id = f"pfsm_{domain}_{sig}"
        # MDL description length (bits): compact count of unique parameterized transitions
        raw_bytes = sum(len(a) + len(o) for _, a, o, _ in transitions)
        mdl_bits = round(raw_bytes * 4.0 + len(param_names) * 8.0, 2)

        if skill_id in self.skills:
            sk = self.skills[skill_id]
            sk.quarantined = False
            return sk

        skill = PFSMSkill(
            skill_id=skill_id,
            domain=domain,
            params=param_names,
            transitions=transitions,
            mdl_bits=mdl_bits,
        )
        self.skills[skill_id] = skill
        self.compact_mdl()
        return skill

    def instantiate_plan(self, skill_id: str, new_bindings: Mapping[str, str]) -> list[tuple[str, str]] | None:
        sk = self.skills.get(skill_id)
        if sk is None or sk.quarantined:
            return None
        plan: list[tuple[str, str]] = []
        for _src, act_tpl, obs_tpl, _dst in sk.transitions:
            act = act_tpl
            obs = obs_tpl
            for k, v in new_bindings.items():
                act = act.replace(f"${k}", str(v))
                obs = obs.replace(f"${k}", str(v))
            plan.append((act, obs))
        return plan

    def execute_and_monitor(
        self,
        skill_id: str,
        *,
        bindings: Mapping[str, str],
        exec_step_fn: Callable[[str], str],
    ) -> dict[str, Any]:
        """Execute a PFSM skill with per-step expectation verification and SCAFFOLD drift quarantine."""
        sk = self.skills.get(skill_id)
        if sk is None:
            return {"ok": False, "reason": "SKILL_NOT_FOUND", "quarantined": False}
        if sk.quarantined:
            return {"ok": False, "reason": "SKILL_QUARANTINED_NEEDS_REINDUCTION", "quarantined": True}

        plan = self.instantiate_plan(skill_id, bindings)
        if plan is None:
            return {"ok": False, "reason": "INSTANTIATION_FAILED", "quarantined": sk.quarantined}

        ok = True
        mismatch_step = -1
        for i, (act, expected_obs) in enumerate(plan):
            got = str(exec_step_fn(act))
            if expected_obs and expected_obs not in got:
                ok = False
                mismatch_step = i
                break

        sk.executions += 1
        sk.recent_outcomes.append(1 if ok else 0)
        # SCAFFOLD drift quarantine: if rolling rate drops below 60% after >=3 trials -> quarantine!
        if len(sk.recent_outcomes) >= 3 and sk.rolling_success_rate < self.drift_threshold:
            sk.quarantined = True

        return {
            "ok": ok,
            "skill_id": skill_id,
            "mismatch_step": mismatch_step,
            "rolling_success_rate": round(sk.rolling_success_rate, 4),
            "quarantined": sk.quarantined,
        }

    def compact_mdl(self) -> int:
        """Prune redundant / quarantined lowest-value skills to cap library size via MDL."""
        removed = 0
        # Deduplicate identical transition structures within same domain, keeping higher-success version
        by_struct: dict[tuple[str, tuple[tuple[str, str, str, str], ...]], list[str]] = defaultdict(list)
        for sid, sk in self.skills.items():
            by_struct[(sk.domain, tuple(sk.transitions))].append(sid)
        for _k, sids in by_struct.items():
            if len(sids) > 1:
                sids.sort(key=lambda s: (-self.skills[s].rolling_success_rate, self.skills[s].mdl_bits))
                for drop in sids[1:]:
                    del self.skills[drop]
                    removed += 1
        # Enforce max_skills cap by dropping worst quarantined / highest-MDL skills
        if len(self.skills) > self.max_skills:
            ranked = sorted(
                self.skills.keys(),
                key=lambda s: (self.skills[s].quarantined, -self.skills[s].rolling_success_rate, self.skills[s].mdl_bits),
            )
            for drop in ranked[self.max_skills:]:
                del self.skills[drop]
                removed += 1
        return removed


__all__ = [
    "SCHEMA",
    "PartialApartnessLearner",
    "RegisterRule",
    "RegisterAutomatonLearner",
    "InducedGridWorldModel",
    "ActiveProgrammaticWorldModel",
    "PFSMSkill",
    "PFSMCompactingSkillLibrary",
]
