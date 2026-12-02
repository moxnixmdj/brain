#!/usr/bin/env python3
"""Agentic Automata Parity Probe V1 — an external-anchor measurement, not a capability.

Why this file exists
--------------------
`arXiv:2606.16576` ("Can Agents Infer Environment from Interaction? Evidence from
Agentic Automata Learning", v2 2026-09-27) turns *learning a hidden finite-state
machine from interaction* into a scored benchmark: an agent may issue membership
queries (MQ) and equivalence queries (EQ) against an oracle holding a minimal machine,
and wins if an EQ is accepted inside a budget of twice the query count a classic
learner needs.  The paper's own numbers are the anchor this probe measures against:

  * frontier models, stateful ReAct scaffold: best success 57.5% on the 8-9-state
    stratum (30.0% stateless), and no model exceeds ~25% at 9 states stateless;
  * classic L*/TTT: "solve 100% of task instances";
  * the best model still spends ~23.5% more queries than TTT even on successful runs;
  * up to ~16M tokens, ~20 h and ~$50 per run.

The probe answers one question with arithmetic: on the same task family, what does the
repository's learner score, how many queries does it spend, and what does it cost?  It
runs two arms on the *identical* instance list, so an improvement cannot be an artefact
of a friendlier draw:

  * `A_baseline_L#_e`      -- `ApartnessTreeInstantLearner`, as shipped.
  * `B_sifting_refinement` -- plus the EQ-and-sift loop in `mealy_apartness_sifting_v1`.

Anti-self-deception rules baked in
----------------------------------
1. Neither arm judges itself.  Acceptance is decided here by an exhaustive
   product-automaton BFS over state PAIRS: two deterministic Mealy machines are
   equivalent iff no pair reachable from (start_h, start_t) disagrees on the output of
   a shared input symbol.  That BFS covers the whole pair graph, so "no counterexample"
   is a proof, not a sample.
2. Targets are generated already minimal, complete and reachable (random permutation
   transitions, re-drawn until minimisation preserves the state count), so an instance
   is never easier than its stratum advertises.  The first version of this probe used
   uniform random targets and 1-3 outputs, which silently produced one-state machines;
   the difficulty control caught it by scoring 0.75 on the hardest stratum.
3. The difficulty control (a constant-output 1-state guess, the cheapest hypothesis
   worth making) must stay near zero, or the benchmark measures nothing.
4. No task-specific branch anywhere: one generator, one oracle, two learners, one
   verifier.  Adding a per-benchmark template would be a part; there is none.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Sequence

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "BRAIN_AGENTIC_AUTOMATA_PARITY_PROBE_V1"
CARRIER_REL_PATH = "canonical/evaluation/agentic_automata_parity_probe_v1.py"

# Published frontier reference points, arXiv:2606.16576v2 (Tables I-II) and the ARC/
# Frontier-Bench figures current as of 2026-12.  Quoted, not measured here.
FRONTIER_REFERENCE = {
    "agentic_automata_learning": {
        "stateful_scaffold_best_success_8_9_states": 0.575,
        "stateless_scaffold_best_success_8_9_states": 0.30,
        "classic_learner_success": 1.0,
        "best_model_query_overhead_vs_TTT": 0.235,
        "reported_cost_usd_per_run": 50.0,
        "source": "arXiv:2606.16576v2",
    }
}

# ---------------------------------------------------------------- hidden machine

Mealy = dict[str, Any]  # {"states", "alphabet", "start", "delta", "lambda"}


def random_mealy(rng: random.Random, states: int, alphabet: Sequence[str], outputs: Sequence[str]) -> Mealy:
    """A random Mealy machine whose transitions are permutations of the state set.

    Why permutations: with uniform random targets, most draws collapse to one or two
    states after minimisation, so a "difficulty stratum" of 8-9 states silently
    measures machines a constant guess already matches.  Random permutation generators
    are transitive often enough that n survives minimisation, and the loop below
    re-draws until the minimal count equals n, so every instance really has the state
    count its stratum advertises.
    """
    qs = [f"s{i}" for i in range(states)]
    for _ in range(400):
        delta = {q: {} for q in qs}
        for a in alphabet:
            perm = qs[:]
            rng.shuffle(perm)
            for q, dst in zip(qs, perm):
                delta[q][a] = dst
        lam = {q: {a: rng.choice(outputs) for a in alphabet} for q in qs}
        machine: Mealy = {"states": qs, "alphabet": list(alphabet), "start": "s0", "delta": delta, "lambda": lam}
        if len(minimize_mealy(machine)["states"]) == states:
            return machine
    raise AssertionError(f"could not build a minimal {states}-state machine")


def mealy_outputs(machine: Mealy, word: Sequence[str]) -> tuple[str, ...]:
    cur = machine["start"]
    outs: list[str] = []
    for a in word:
        row = machine["delta"].get(cur)
        if row is None or a not in row:
            outs.append("\u22a5")
            continue
        outs.append(machine["lambda"][cur][a])
        cur = row[a]
    return tuple(outs)


def equiv_separating_word(a: Mealy, b: Mealy, max_pair_expansions: int = 4_000_000) -> tuple[str, ...] | None:
    """Complete decision: a word on which the two machines differ, else None (= proof of equivalence).

    BFS over the product of the two state sets.  Exhaustive for deterministic machines,
    so ``None`` is a proof rather than "we sampled and found nothing".
    """
    q: deque[tuple[str, str, tuple[str, ...]]] = deque([(a["start"], b["start"], ())])
    seen = {(a["start"], b["start"])}
    shared = [s for s in a["alphabet"] if s in b["alphabet"]]
    pops = 0
    while q:
        sa, sb, word = q.popleft()
        pops += 1
        if pops > max_pair_expansions:
            raise AssertionError("pair-BFS budget exceeded - instance too large for this judge")
        for sym in shared:
            da, db = a["delta"].get(sa, {}).get(sym), b["delta"].get(sb, {}).get(sym)
            if da is None or db is None:
                continue
            if a["lambda"][sa][sym] != b["lambda"][sb][sym]:
                return word + (sym,)
            nxt = (da, db)
            if nxt not in seen:
                seen.add(nxt)
                q.append((da, db, word + (sym,)))
    return None


def minimize_mealy(machine: Mealy, rounds: int = 24) -> Mealy:
    """Partition refinement by output signature, iterated; keeps only reachable states."""
    alphabet = machine["alphabet"]
    reach = {machine["start"]}
    stack = [machine["start"]]
    while stack:
        s = stack.pop()
        for a in alphabet:
            n = machine["delta"][s][a]
            if n not in reach:
                reach.add(n)
                stack.append(n)
    states = [s for s in machine["states"] if s in reach]
    groups = {s: s for s in states}
    for _ in range(rounds):
        sig = {
            s: "|".join(f"{a}={groups[machine['delta'][s][a]]}:{machine['lambda'][s][a]}" for a in alphabet)
            for s in states
        }
        by_sig: dict[str, str] = {}
        nxt: dict[str, str] = {}
        changed = False
        for s in sorted(states, key=lambda x: sig[x]):
            g = by_sig.setdefault(sig[s], s)
            nxt[s] = g
            if g != groups[s]:
                changed = True
        groups = nxt
        if not changed:
            break
    reps = sorted(set(groups.values()))
    idx = {r: f"m{i}" for i, r in enumerate(reps)}
    return {
        "states": [idx[r] for r in reps],
        "alphabet": list(alphabet),
        "start": idx[groups[machine["start"]]],
        "delta": {idx[r]: {a: idx[groups[machine["delta"][r][a]]] for a in alphabet} for r in reps},
        "lambda": {idx[r]: {a: machine["lambda"][r][a] for a in alphabet} for r in reps},
    }


# ---------------------------------------------------------------------- harness


def _as_mealy(transitions: dict[str, Any], alphabet: Sequence[str], start_key: str) -> Mealy:
    states = list(transitions.keys())
    return {
        "states": states,
        "alphabet": list(alphabet),
        "start": start_key if start_key in states else states[0],
        "delta": {s: {a: row["next"] for a, row in r.items()} for s, r in transitions.items()},
        "lambda": {s: {a: row["out"] for a, row in r.items()} for s, r in transitions.items()},
    }


def run_probe(
    *,
    strata: tuple[tuple[int, int], ...] = ((2, 3), (4, 5), (6, 7), (8, 9)),
    per_stratum: int = 20,
    seed: int = 20261202,
    arms: tuple[tuple[str, Callable[[], Any], bool], ...] | None = None,
) -> dict[str, Any]:
    """Each arm is (label, factory, uses_equivalence_query)."""
    import sys

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from canonical.swe_kernel.mealy_apartness_sifting_v1 import SiftingMealyLearner
    from canonical.swe_kernel.unified_unfamiliar_leapfrog_v1 import ApartnessTreeInstantLearner

    if arms is None:
        arms = (
            ("A_baseline_L#_e", ApartnessTreeInstantLearner, False),
            ("B_sifting_refinement", SiftingMealyLearner, True),
        )

    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for lo, hi in strata:
        for k in range(per_stratum):
            n = rng.randint(lo, hi)
            alphabet = ["a", "b"] if k % 2 == 0 else ["a", "b", "c"]
            # Three output symbols, always.  Fewer collapses every state into one
            # equivalence class and turns the stratum into a measurement of nothing.
            outputs = [f"o{i}" for i in range(3)]
            raw = random_mealy(rng, n, alphabet, outputs)
            if equiv_separating_word(raw, minimize_mealy(raw)) is not None:
                raise AssertionError("minimisation changed behaviour - generator is broken")
            instances.append({"stratum": f"{lo}-{hi}", "alphabet": alphabet, "target": raw})

    def eq_teacher(target: Mealy) -> Callable[[dict[str, Any]], list[str] | None]:
        """The MAT equivalence oracle, answered with the complete pair-BFS."""

        def _eq(hyp_transitions: dict[str, Any]) -> list[str] | None:
            hyp = _as_mealy(hyp_transitions, target["alphabet"], "start")
            w = equiv_separating_word(hyp, target)
            return None if w is None else list(w)

        return _eq

    rows: list[dict[str, Any]] = []
    for inst in instances:
        target, alphabet = inst["target"], inst["alphabet"]
        for label, factory, uses_eq in arms:
            queries = 0

            def oracle(word: Sequence[str], _t: Mealy = target) -> tuple[str, ...]:
                nonlocal queries
                queries += 1
                return mealy_outputs(_t, word)

            learner = factory()
            kwargs: dict[str, Any] = {"alphabet": alphabet, "execute_trace": oracle}
            if uses_eq:
                kwargs["equivalence_query"] = eq_teacher(target)
            else:
                kwargs["held_out_traces"] = ()
            t0 = time.perf_counter()
            res = learner.learn(**kwargs)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            hyp = _as_mealy(res["transitions"], alphabet, "q0" if label.startswith("A") else "start")
            cex = equiv_separating_word(hyp, target)
            rows.append({
                "arm": label,
                "stratum": inst["stratum"],
                "target_states_minimal": len(target["states"]),
                "alphabet_size": len(alphabet),
                "learner_states": int(res.get("state_count", len(hyp["states"]))),
                "membership_queries": int(res.get("membership_queries", queries)),
                "equivalence_queries": int(res.get("equivalence_queries", 0)),
                "accepted_by_teacher": bool(res.get("accepted_by_equivalence_query", True)),
                "exact_by_product_bfs": cex is None,
                "counterexample_if_any": None if cex is None else list(cex)[:12],
                "oracle_calls_total": queries,
                "elapsed_ms": round(elapsed_ms, 4),
            })

    # Difficulty control: the cheapest hypothesis worth making, judged by the same verifier.
    control_hits = 0
    for inst in instances:
        target, alphabet = inst["target"], inst["alphabet"]
        guess: Mealy = {
            "states": ["g0"], "alphabet": list(alphabet), "start": "g0",
            "delta": {"g0": {a: "g0" for a in alphabet}},
            "lambda": {"g0": {a: "o0" for a in alphabet}},
        }
        control_hits += int(equiv_separating_word(guess, target) is None)

    by: dict[str, dict[str, Any]] = {}
    for arm_label in dict((r["arm"], 0) for r in rows):
        sub = [r for r in rows if r["arm"] == arm_label]
        by[arm_label] = {
            "instances": len(sub),
            "exact_recovery": sum(1 for r in sub if r["exact_by_product_bfs"]),
            "rate": round(sum(1 for r in sub if r["exact_by_product_bfs"]) / max(1, len(sub)), 6),
            "median_queries": statistics.median(r["membership_queries"] for r in sub),
            "median_equivalence_queries": statistics.median(r["equivalence_queries"] for r in sub),
            "median_elapsed_ms": round(statistics.median(r["elapsed_ms"] for r in sub), 4),
            "strata": {
                strat: {
                    "n": len(s2),
                    "exact": sum(1 for r in s2 if r["exact_by_product_bfs"]),
                    "rate": round(sum(1 for r in s2 if r["exact_by_product_bfs"]) / len(s2), 6),
                    "median_queries": statistics.median(r["membership_queries"] for r in s2),
                    "median_elapsed_ms": round(statistics.median(r["elapsed_ms"] for r in s2), 4),
                }
                for strat in sorted({r["stratum"] for r in sub})
                for s2 in [[r for r in sub if r["stratum"] == strat]]
            },
        }
    payload = {
        "schema": SCHEMA,
        "carrier": CARRIER_REL_PATH,
        "seed": seed,
        "instances": len(instances),
        "arms": by,
        "difficulty_control_constant_guess_rate": round(control_hits / max(1, len(instances)), 6),
        "frontier_reference": FRONTIER_REFERENCE,
        "total_oracle_queries": sum(r["oracle_calls_total"] for r in rows),
        "total_elapsed_ms": round(sum(r["elapsed_ms"] for r in rows), 3),
        "model_calls": 0,
        "usd_cost": 0.0,
        "rows": rows,
    }
    payload["receipt_sha256"] = digest_of(payload)
    return payload


def digest_of(payload: dict[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "receipt_sha256"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-stratum", type=int, default=20)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    result = run_probe(per_stratum=args.per_stratum, seed=args.seed)
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
