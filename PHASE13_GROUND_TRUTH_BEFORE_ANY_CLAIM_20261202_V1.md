# PHASE 13 — GROUND TRUTH BEFORE ANY CLAIM (2026-12-02)

Sandbox measurement, not a receipt of independent verification. Every number below was
produced in this sandbox on 2026-12-02 by the commands shown, or is quoted with a source.
No number in this file is inherited from a saved receipt dated before today.

---

## 1. Three things that were being repeated and are simply not true here

| Claim being carried forward | Measured today | Command |
|---|---|---|
| "`canonical/runtime/instant_learning_unified_spine_v1.py` (5,778 lines) with `synthesize_greenfield_from_spec`, `solve_math_symbolic`, `explore_and_compile_world`" | **That file does not exist.** Neither do those three function names, anywhere in the tree (0 hits repo-wide). | `find . -name "*unified_spine*"` → nothing; `grep -rIl synthesize_greenfield_from_spec .` → 0 |
| "Phase 12 wired the organs; `4/4` real upstream repairs PASS; `10/10` adversarial probe; `10/10` blind split" | **Nothing from that phase is in this working tree.** `git status` clean at `d925f5bc`, a shallow clone of `main`; the branch tip is PR #7163's merge. No Phase 11/12 artefact is present, so none of those scores can be reproduced from what is here. | `git log --oneline \| wc -l` → 1 (shallow); `git status --short` → empty |
| "we ran the substrate lanes" | **The substrate was empty: `modules_present=0/10`** (pytest, hypothesis, tree_sitter, tree_sitter_languages, coverage, mypy, ruff, bandit, crosshair, z3 all missing). Any z3/tree-sitter/pytest number claimed *in this sandbox* before today was measuring an environment gap. `sympy` is still absent — it is not in the pinned manifest, so `solve_formal_stem` lanes fail closed here. | `python3 scripts/restore_substrate_v1.py --check` (before), then `... restore_substrate_v1.py` → `SUBSTRATE_READY 10/10` |

Consequence: the honest baseline is not `0/10`, `4/4`, or `7/7`. It is **"unknown, and
the instruments were not installed."** Both instruments and numbers are started below.

## 2. Fresh measurement of what the "unified runtime" actually is

Measured over the whole tree with an import-graph scan (static, `from|import` edges):

| Quantity | Value |
|---|---|
| Python files in repo | 6,709 |
| Modules in `canonical/runtime/` | **2,316** |
| Lines in `canonical/runtime/` | **693,117** |
| Reachable from `brain_unified_model_v1` / `astra_runtime` / `live_brain_route_admission_v1` / the federation | **711** (the same 711 — one connected core) |
| Reachable from `universal_epistemic_kernel_v1` | 27 |
| Referenced **only** by test files | **1,032** |
| Referenced by nothing at all | **210** (30,586 lines) |
| Mutual 2-cycles in the import graph | 34 |
| `import` latency of the front door | 0.288 s wall, whole process |

Read that as a bill, not a boast: **1,242 of 2,316 runtime modules are not in the
unified runtime.** A module the runtime never calls is a part. Elon's step 2 applies to
1,242 of them. The 711-module core importing in 0.29 s is the part worth keeping.

## 3. The capability that is actually real, measured today

`canonical/swe_kernel/unified_unfamiliar_leapfrog_v1.run_unfamiliar_six_moves_suite()`
runs, needs no substrate, and passes:

```
SUITE elapsed 0.068s   all_pass=True   model_calls=0
  move_0_apartness_lsharp          True   0.138 ms
  move_1_angelic_sygus_swe         True   22.99 ms
  move_2_protocol_lift_and_oracle  True   0.161 ms
  move_3_semiring_jtms_meme        True
  move_4_minimax_interrogation     True   26.07 ms
  move_5_zero_llm_alphaevolve      True    1.13 ms
```

This is genuine: a table-free `L#_e` Mealy learner, a SyGuS repair engine, a
protocol-lifter, a semiring JTMS, a minimax version-space interrogator, a MAP-Elites
code evolver — six moves, 68 ms, zero weights. It is **not** proof of generalisation,
because the suite supplies its own examples; that is the circularity we were warned
about. So it was re-measured against an outside anchor:

## 4. External anchor: the benchmark where our approach *should* win, and loses

`arXiv:2606.16576v2` (Sep 2026) makes "recover a hidden finite-state machine from
interaction" a scored task: the agent gets membership and equivalence queries; budget is
2× what a classic learner needs; the paper reports that **classic L\*/TTT solve 100% of
instances** while **the best frontier model reaches 57.5% (stateful scaffold) / 30.0%
(stateless) on 8–9-state targets**, spends ~23.5% more queries than TTT on its own
successful runs, and costs up to 16M tokens, 20 h and ~$50 per run.

`canonical/evaluation/agentic_automata_parity_probe_v1.py` reproduces that task family
with the same two-query oracle model, and judges neither arm by its own output: a
hypothesis is correct iff an exhaustive product-automaton BFS finds **no** separating
word over the whole pair graph. 80 instances, 4 strata, seed 20261202. Two draws of the generator (the RNG stream shifts
when the rejection sampler changes) give 33/80 and 37/80 — report the range, not the max:

| Stratum (minimal states) | shipped learner `A_baseline_L#_e` | frontier best (paper, stateful) | classic L\*/TTT (paper) |
|---|---|---|---|
| 2–3 | **20/20 = 100%** (95% on the V1 draw) | — | 100% |
| 4–5 | **10/20 = 50%** (45% on the V1 draw) | — | 100% |
| 6–7 | **3/20 = 15%** (10% on the V1 draw) | — | 100% |
| 8–9 | **4/20 = 20%** | **57.5%** | **100%** |
| total | **37/80 = 46.3%** (V2 receipt) / **33/80 = 41.3%** (V1, first draw of the same generator) | | |
| cost | 2,373–2,500 queries, **12.4–805 ms for the whole A/B**, 0 model calls, **$0.00** | ~$50/run | — |

Difficulty control included in the same receipt: a constant-output 1-state guess scores
**0.00–0.05**, so the instances are not vacuous.

**Verdict: on this family we are behind the frontier, and behind the classic algorithm
we claim to implement.** The headline is not the 41%; it is the *shape* — 95% at 2–3
states and 10–15% at 6–9. That shape is a specific bug, not a lack of cleverness.

### Root cause (found by reading, then confirmed by the query counts)

`ApartnessTreeInstantLearner` grows an observation tree, merges every frontier node into
a basis state it cannot yet *prove* apart, and stops when a round promotes nothing. It
has **no conjecture → equivalence-query → sifting loop**. Untested distinctions become
silent merges. Median 39 membership queries for an 8–9-state target (Angluin's bound is
≈|A|·n² ≈ 160) proves it is not out of budget — it refuses to look.

### The fix attempted today, and its honest status

`canonical/swe_kernel/mealy_apartness_sifting_v1.py` adds exactly the missing loop
(conjecture -> equivalence query -> sift the counterexample's prefixes). Full 80-instance
A/B on identical instances with the identical judge:

| Arm | exact | 2–3 | 4–5 | 6–7 | 8–9 | med MQ | med EQ | med ms |
|---|---|---|---|---|---|---|---|---|
| A baseline `L#_e` | **37/80** | 20/20 | 10/20 | 3/20 | 4/20 | 22 | 0 | 0.15 |
| B + sifting refinement | **7/80** | 6/20 | 1/20 | 0/20 | 0/20 | 290 | 62 | 11.3 |

**B is worse than the baseline and is NOT to be wired into the front door.** It burns its
whole equivalence budget (62 of 64) on every instance, i.e. it livelocks. Four causes were
found and removed in sequence — (1) counterexample prefixes not extended one step,
(2) the merge target's suffix never queried, so `apart()` could not see a difference the
counterexample had already proved, (3) an unbounded "grow the tree one step everywhere"
fallback that consumed memory until the kernel SIGKILLed the run (exit 137), (4) sifting
stopping at the first promotable prefix instead of every one. Removing all four moved B
from 1/12 to 7/80: real, but not the cure.

Remaining hypothesis, untested, stated as a checkable invariant rather than a plan: B's
closure only ever classifies **children of basis nodes**, so a merged (non-basis) node's
own transitions are never constrained. The quotient therefore need not be well-defined,
and a counterexample can be un-siftable — no `merged` pointer on the path is both wrong
and *provably* wrong from what has been observed. Classic TTT avoids this by keeping the
row set suffix-closed and enforcing consistency across **all** rows, not just basis rows.
That, not a new organ, is the next edit; and it must beat **37/80** on this receipt before
it is called anything.

The one instance where B does behave (`self_check()`, a 2-state machine) converges in
**2 equivalence queries and 6 membership queries** — 0.6 ms. So the loop is not dead code:
it terminates fast when the merges are recoverable and never terminates when they are not.

## 5. The 3-factor gate, with the real numbers (no conditional-accuracy trick)

`P_real = P(x in G) x P(found | x in G, T_max) x P(sound | found)` on the
hidden-FSM-from-interaction family, measured today on the same 80 instances:

| Factor | Baseline (A) | Fix attempt (B) | Requirement |
|---|---|---|---|
| P(x in G) — grammar coverage | **1.00** (any finite Mealy machine over Sigma is in range; the generator produced all 80 and each was re-verified minimal) | 1.00 | — |
| P(found \| ·, T) | **0.463** | **0.087** | >= 0.90 to match classic; frontier best 0.575 at the hard stratum |
| P(sound \| found) | **1.00** (pair-BFS equivalence = proof, not sample) | 1.00 | — |
| **product** | **0.46** | **0.09** | **>= 0.90** |

Both coverage and soundness are already 1.0, so **the whole gap lives in one term**:
`P(found | ·, T)`. No new organ, no engine, no model buys it — and equally, no new organ
*should* be written to buy it. The classic algorithm that does buy it (L*/TTT, 100% on the
same oracle model) is ~150 lines and already half-present in this repo.

Receipts: `canonical/verification/AGENTIC_AUTOMATA_PARITY_PROBE_20261202_V1.json`
(sha a15e08ea4e9759f2, single-arm) and `..._V2.json` (sha 6144c0e50e2ec3fc, A/B). Both
carry the per-instance rows, the difficulty control, and the query ledger.

## 6. Frontier anchors as of today (quoted, not measured here)

* SWE-bench Verified: **retired by OpenAI (Feb 2026)** — 59.4% of a sampled failed subset
  had flawed tests; contamination lets models recite gold patches. Reported 95–97% at
  saturation, so it no longer discriminates. **Do not target it.**
* SWE-bench Pro (Scale): ~30% of the public split broken per OpenAI's July 2026 retraction
  of its own recommendation; frontier ≈80%.
* Frontier-Bench v0.1 (Jul 2026, 74 tasks): GPT-5.6 Sol 34.4%, Fable 5 33.8%, Opus 4.8
  21.1% — currently the most discriminative coding-agentic board.
* OSWorld 2.0 (Jun 2026): Opus 5 (max) **31.4% binary / 68.3% partial**, ~318 tool calls
  per task (vs ~30 in 1.0).
* ARC-AGI-3: scored by RHAE = (human_actions/agent_actions)², capped 1.15/level — **speed
  is the metric**, not just success. 0.51% (Mar 2026) → 62.7% standard harness / 99.9%
  provider-adapter harness (Sep 2026); NVIDIA AVO reports 100.00 RHAE on the 183 public
  levels in 6,624 actions, ~12% fewer than VISTA. Sources: [10](https://arcprize.org/blog/astra),
  [NVIDIA](https://developer.nvidia.com/blog/nvidia-avo-reaches-100-on-arc-agi-3-demonstrating-a-frontier-level-general-purpose-architecture-for-long-horizon-autonomous-agents/),
  [o-mega](https://o-mega.ai/articles/the-best-ai-agent-evals-and-benchmarks-full-2025-guide).
* The single most transferable finding: **the same weights went 62.7% → 99.9% purely
  because the harness persisted and reused what the agent had already learned** (3.66×
  faster, 49% fewer tokens). That is a *learning-and-memory* result, not a scale result.
  It is our exact thesis, and it is why instant learning is underused here rather than
  under-built.
* Localization is the real SWE bottleneck: given the issue text alone, models name the
  right files 63–65% on Verified and 12% on a held-out equivalent
  ([backgrind](https://backgrind.com/blog/agentic-coding-benchmarks-2026/)). In the gate
  above that is precisely `P(x ∈ G)`, which we already hold at 1.0 — an advantage being
  spent on nothing.

## 7. What to do, in Elon's order

**Question.** The target is not "pass a benchmark"; it is one loop that learns a model
from interaction and plans on it. Every lane in `solve()` that instead *recognises* a
task shape is on trial.

**Delete.** 1,032 test-only + 210 orphaned modules (30,586 lines) in `canonical/runtime`.
Delete or absorb into the 711-module core; each must answer "who calls me, and what did
the call buy?" Nothing merges that adds a branch matching a benchmark's surface text.

**Simplify.** Collapse the six moves to the four primitives they all are: **observe →
distinguish (apartness) → conjecture → refute (EQ/counterexample)**, with the environment
as teacher. Move 1 is that loop over edit-locations, move 4 over a version space, move 5
over a mutation space, move 3 is its memory. `solve()`'s ~20 mode branches become a
teacher-shaped argument.

**Accelerate.** Budget in *actions and milliseconds*, not passes: 12.4 ms for 80 machines
against ~$50 and 20 h per frontier run is the moat. Add RHAE-style action counting to
`agentic_automata_parity_probe_v1.py` and publish it beside the score.

**Automate.** Run the probe on every PR; a stratum that drops is red. Never let a self-
supplied example set count as evidence again — the judge must be an oracle the learner
cannot write.

**Next single step (blocking, sized in hours).** Make the refinement arm beat 37/80 by
enforcing consistency over *all* rows, not only children of basis nodes (suffix-closed row
set, TTT discipline). Gate: same file, same seed, same judge, arm B > arm A on the 8–9 and
6–7 strata and >= 78/80 overall. Instrument one 4-state instance printing per-EQ
`len(basis)` plus the counterexample; if `len(basis)` stalls below the target's state count
the merges are the fault, if it overshoots the closure is.

**Second step.** Port the *same* judge pattern to the lanes that matter — `boltons` +
`more-itertools` + `itsdangerous` repair fixtures on disk, `MEME_PROTOCOL_BENCH_V1`,
`meme_protocol_bench_v1.py`, `frontier_bench_v1.py` — so every future claim carries a
verifier the system under test cannot author.

**Third step.** Add `sympy` to the pinned manifest (or delete the lanes that need it),
then re-measure `solve_formal_stem` instead of quoting it.

## 8. Standing rule this file asks us to keep

A score is only a number if a *judge we cannot write* produced it. Before any claim of
parity, publish: the generator's provenance, the verifier's completeness argument, a
difficulty control, and the query/latency/cost ledger. `P(x ∈ G)` must be measured on
instances nobody designed for us — otherwise we are back to `0/10`, only slower.
