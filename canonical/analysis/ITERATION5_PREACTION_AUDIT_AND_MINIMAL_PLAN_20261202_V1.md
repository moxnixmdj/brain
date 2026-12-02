# Iteration 5 — Pre-Action Audit, Capability Map, and Minimal Plan (2026-12-02 V1)

Mandate: build real advanced intelligence with the least machinery. Question → Delete →
Simplify → Accelerate → Automate. Measure BEFORE acting with the non-circular gate
`P_real(pass) = P(x∈G) × P(found | x∈G, T_max) × P(sound | found)` on real unmodified
tasks — the Phase 11+ probes and a brand-new unseen 10-task blind split. Declare failure
honestly and revise until the math reaches today's frontier.

---

## 0. Honest declaration of prior failure (Phase 11–12)

Phase 11's `7/7 parity` and `122/122 PASS` were **conditional in-template accuracy**:
the gate implicitly treated grammar coverage `P(x∈G)` as 1.0. On 10 normal out-of-family
tasks the same runtime scored **0/10**. The `5/5` Blind Gauntlet used siblings from the
same template buckets. Wiring counts (`load_hidden_organ` 42/92) did not expand reachable
search grammar. Therefore, per the standing rule, **every prior parity claim is void**;
this document restarts measurement from zero on the honest gate.

Local fixture results that remain valid (real, on-disk, `pre_rc=1 → post_rc=0`):
`boltons/bits_capacity`, `boltons/unit_boundary`, `more-itertools/ichunked_zero`,
`more-itertools/chunked_even_zero` — 4/4 on the historical repair fixtures (seeded
repository-derived faults, NOT upstream SWE-bench tasks).

## 1. Today's frontier (measured 2026-12-02)

| Capability | Frontier today | Evidence |
|---|---|---|
| GitHub-issue repair (Python) | SWE-bench Verified top 76.80% bash-only (Claude 4.5 Opus high, 2026-02-17); OpenAI **retired** Verified 2026-02-23 as contaminated; SWE-bench Pro (1,865 tasks, 41 repos) is the board to quote | swebench.com board; OpenAI retirement note |
| Patch soundness | 44.6% of test-passing probe blocks changed behavior away from the developer fix (7,660-run audit, 2026-11-28) — passing tests ≠ sound patch | testmuai.com/blog/swe-bench-verified-unneeded-code |
| Interactive world models | ARC-AGI-3: GPT-5.6 Sol 7.8% (first meaningful progress, 2026-07); Astra 62.7% standard harness → 99.9% with state-carrying Provider Adapter on Semi-Private (2026-09) | arcprize.org/blog/astra |
| Long-horizon computer use | OSWorld 2.0 (108 workflows, median 1.6 h human): best 20.6% at launch (Claude Opus 4.8) → 44.33% (Claude Opus 5, 2026-11 version); failures = lost constraints, unverified state | arXiv 2606.29537; x-apps.dev board 2026-11-11 |
| Test-time / continual learning | EvoLib (2605.14477): evolving library of knowledge abstractions with Information-Gain credit, no parameter updates; beats Dynamic Cheatsheet / ReasoningBank under matched compute; robust to interleaved task streams. Evo-Memory benchmark (2511.20857) formalizes streaming memory evolution | arXiv |

**Frontier lessons that change our plan.** (1) The gap between 85% short-horizon GUI and
20–44% long-horizon workflows is *state tracking and verification*, not motor control —
exactly what symbolic transition systems (our STRIPS+/Petri/Mealy organs) model natively.
(2) The ARC-AGI-3 harness jump (62.7% → 99.9% by carrying opaque reasoning state between
requests) validates our continual-instant-learning thesis: **persistent distilled state is
worth more than raw capability**. (3) Test-time skill libraries with principled credit
assignment are the frontier mechanism we must match — our ConceptLibrary + error-law
memory is the same family and must be measured the same way (streaming, once-per-task).

## 2. Capability map of hidden organs actually found in THIS checkout

The search problem ("hidden capabilities under non-obvious names") resolved to four
mega-engines that the unified spine does **not** import, plus two synthesizers it does not
use for general search:

| Organ (path) | Real API | Complexity class it expands |
|---|---|---|
| `canonical/swe_kernel/egraph_and_deductive_synthesizer_v1.py` | `EGraph` (find/union/rebuild/extract_best), `prove_equal`, `synthesize_from_examples`, `abduce_strongest_postcondition` | equality-saturation canonicalization; output-shape abduction |
| `canonical/swe_kernel/first_principles_mental_cegis_v1.py` | `SemanticMeaningIR.lift_*`, `egraph_canonicalize`, `run_cegis`, multi-language lowering | mental (in-search) CEGIS with metamorphic + induction verification |
| `canonical/swe_kernel/metamorphic_habitation_zipper_v1.py` | `mine_repo_idiom_profile`, `localize_fault_multisignal`, `generate_type_habitation_candidates` | multi-signal fault localization + idiom-constrained repair |
| `canonical/swe_kernel/concept_library_v1.py` | `ConceptLibrary`, `eval_pure_ast_function`, safe AST interpreter | distilled concept memory with provenance (continual instant learning) |
| `canonical/swe_kernel/angelic_oe_synthesizer_v1.py` | `synthesize_oe_expression` | observational-equivalence expression synthesis (already general) |
| `canonical/runtime/futamura_leapfrog_kernel_v1.py` | `FutamuraLeapfrogKernel.compile_task_family` | partial evaluation of task families into compiled solvers (Rung-0 compile-away) |
| `canonical/swe_kernel/unified_fast_spine_v1.py` | `solve_unseen_by_instant_learning` (modes: blackbox_mechanism / code_repair / prose_guide / demonstration), `repair_function_fast` | the ONE unified runtime to land everything into |
| `canonical/runtime/universal_epistemic_kernel_v1.py` | `solve_arbitrary_environment`, zero-prior CLI self-healing | cross-environment epistemic acquisition |

**Dormancy audit (this checkout):** `unified_fast_spine_v1.py` imports none of the four
swe_kernel mega-engines; `solve_unseen_by_instant_learning` has no general typed
program-synthesis mode; mental CEGIS and egraph closure are never run inside the solve
loop; concept-library distillation is not triggered by successful solves. Per the standing
rule, none of these count as capabilities until their wiring measurably expands reachable
grammar or coverage.

## 3. The ungameable gate (restated, operative)

```
P_real(pass) = P(x∈G)         # task is inside the reachable grammar of the unified search
             × P(found | x∈G, T_max)   # search finds a candidate within budget
             × P(sound | found)        # verifier accepts only sound fixes
```

Measurement protocol (non-circular):
1. **Real unmodified tasks only.** No task is authored to match a solver primitive.
   The fresh blind split is generated from seeds and task families that have never
   appeared in any template, test, or curriculum in the repository (verified by grep).
2. **Coverage counted outside the gate.** A task outside G counts 0 regardless of
   in-template accuracy. `P(x∈G)` is measured by running the solver cold on the task —
   never inferred from design documents.
3. **Soundness is externally checked** on every accepted fix: held-out audit cases,
   property/metamorphic checks, and neighbor tests (no new failures).
4. **Fresh every session.** Stale receipts (HARD-51 `0/51`, Django `20261113`, QuixBugs
   `20261111`, MiniWoB `20261111`) are historical only and will not be cited as current.

## 4. Minimal plan (the least machinery that can clear the gate)

Per "the best part is no part": one kernel, not nine systems.

**P0 — Freeze the measurement (do first, before any wiring).**
Build `canonical/tools/fresh_blind_split_v1.py`: generates 10 unseen tasks from a fresh
seed across 10 distinct complexity classes (exact-CAS identity, typed pure-function
synthesis, iterator chunking, encoding round-trip, STRIPS planning, string relation,
CLI contract, prose→rule reasoning, stream windowing, repair), each with hidden audit
cases, runs any solver cold under `T_max`, and emits the P_real decomposition per task.
Also re-run the two real fixture curricula (`historical_repair_curriculum_v1`,
`retained_repair_curriculum_v1`) as the real-project anchor.

**P1 — Unify, do not add.** Land the four dormant organs INSIDE
`solve_unseen_by_instant_learning` as search stages of one loop:
- Stage A (coverage): `synthesize_oe_expression` + bottom-up typed OE enumeration —
  expands the entire class of pure typed expressions, not one task.
- Stage B (search): mental CEGIS (`first_principles_mental_cegis_v1`) as the candidate
  refiner with metamorphic/boundary/fuzz/induction checks — expands verification class.
- Stage C (canonicalization): `EGraph` closure + `extract_best` — expands rewrite class.
- Stage D (continual learning): on verified success, anti-unify the winning program with
  prior solutions into `ConceptLibrary` entries (generalized laws, not task recipes);
  on failure, record refute-able error laws (already in the epistemic kernel).
- Delete: any keyword/template branch found by the P0 corpus; any organ that P0 shows
  adds no grammar (imports/wiring counts do not count).

**P2 — Accelerate.** Rung-0 compile-away via `futamura_leapfrog_kernel_v1` only for task
*families* that P0 proved inside G (measured speedup, no new machinery).

**P3 — Re-measure and iterate.** Re-run P0 + fixtures after P1. If `P_real` is below the
declared frontier line, declare failure in this file's ledger and redesign (per mandate).

## 5. Failure ledger (live — MEASURED 2026-12-02, post-P1)

Gate: `P_real = P(x∈G) × P(found|x∈G,T_max) × P(sound|found)`. T_max = 10 s solver
budget per task, ensemble budget 5× for the `in_G` check (A8 row: ensemble skipped,
in_G conservatively false). Per-task shards + merged receipt:
`canonical/Immediate_Results/FRESH_BLIND_SPLIT_20261202_V1.json`.

| Measurement | P(x∈G) | P(found\|x∈G,T_max) | P(sound\|found) | P_real | Verdict |
|---|---|---|---|---|---|
| Phase 11 (prior session) | unmeasured | 7/7 in-template | untested | ~0 (0/10 out-of-family) | **FAILURE — void, circular** |
| P0 baseline (pre-P1, this checkout) | A 0.11 / B 0.0 | — | — | A 0.11 (1/9) / B 0.0 (0/10) | measured, e.g. 5 found-but-unsound overfits |
| **P1 unified entry (Iteration 5)** | **A 0.111 / B 0.10** | **A 1.0 / B 1.0** | **A 1.0 / B 1.0** | **A 0.111 (1/9 sound) / B 0.10 (1/10 sound)** | real gains, frontier gap OPEN |
| Real fixtures (historical + retained repair curricula) | — | — | — | 39 passed + 16 subtests | real-project anchor intact |

Per-task failure attribution (P1): SOUND_PASS = A3 (edit_distance, R1 repair),
B9 (round_half_even, R2 universal-delta: runtime-discovered `decimal.ROUND_HALF_EVEN`
sibling substitution — new complexity class, no task rule). SOUNDNESS_MISS = B6
(josephus overfit passes 9 visible, fails hidden), B10 (glob_match overfit; also
R0-recalled a previously distilled wrong concept — library admission needs a hidden-
style validation before distillation). SEARCH/COVERAGE_MISS = A1, A2, A4, A5, A6, A7,
A8, A9, B1–B5, B7, B8: fold/while grammars did not reach the needed programs within
T_max (RLE, roman, group_by, merge_intervals are IN the grammar but unreached;
topo/BFS/sokoban/spiral/doomsday/glob/ui/DP classes are structurally outside it).

### Declared failure vs today's frontier (mandate §"if the math does not reach
today's frontier, declare failure and revise")

Projected real capability on this distribution: P_real ≈ 0.10–0.11. Today's frontier
coding/computer-use systems operate far above this (cf. §1). **FAILURE DECLARED.**
Iteration 6 redesign (the revise loop continues; no task patches):

1. **Reachability, not grammar, is the binding constraint for in-G families.** The
   fold/while enumerator must grow search reach: value-level OE pre-pruning of STEP
   candidates against required (acc,it) transitions, beam over partial trajectories,
   and staged MDL deepening instead of fixed pool slices. Target: B1, B2, B5, B6, A1,
   A4, A8 in-G finds within T_max.
2. **Soundness gate before distillation.** B10 showed the concept library can recall
   and re-serve an overfit. Admission must require a held-out/metamorphic check
   (wire `first_principles_mental_cegis_v1` boundary/fuzz verification here), and
   recall must mark unverified concepts as provisional.
3. **Structural synthesis classes**: DP schema (edit/glob-class), best-first search
   schema (BFS/sokoban/topo-class), and class-with-invariant schema (MinStack-class)
   are one complexity class each — add exactly these three schemas, no others.
4. **Acceleration**: enforce hard wall-clock stages (R1 currently overshoots its
   alarm under internal try/except) via subprocess isolation per stage.

## 6. Artifact index (this iteration)

- `canonical/tools/fresh_blind_split_v1.py` — the ungameable gate harness (19 tasks,
  hidden audits, P_real decomposition, shard/merge receipt flow).
- `canonical/swe_kernel/unified_fast_spine_v1.py` — Iteration 5 block: typed OE
  program synthesis (expression/fold/while + comprehension/pair/dict-universal
  forms), universal-delta repair algebra, `UnifiedFastSpine.solve_task_unified`
  (R0 recall → R1 repair → R2 delta → R3 OE synthesis → D distill into
  `concept_library_v1.CompoundingConceptLibrary`).
- `canonical/Immediate_Results/FRESH_BLIND_SPLIT_20261202_V1.json` — measured receipt.

## 7. What is explicitly NOT claimed

- No external benchmark (SWE-bench Pro/V2, ARC-AGI-3, OSWorld 2.0, HLE) result is
  claimed or implied. Their harnesses are not in this workspace (no Docker repos, no live
  Chromium, no full datasets). `AGENTS.md` forbids unsupported claims; the ledger above
  is the only measurement record.
- No architectural projection is presented as an implemented capability.
