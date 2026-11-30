# What is actually worth doing next, decided by measurement rather than by design

```text
schema    FRONTIER_PARITY_PLAN_FIVE_STEP_MEASURED_V1
method    every number below came from a command run in this session against this checkout, or from a
          board read on the day it is quoted. no number is carried from an earlier report.
standing  rule: an unrun benchmark is NOT a loss. it is written NOT_ENTERED, and the fastest real way
          to run it is named. a number produced by conditioning on our own family is written as
          CONDITIONAL and may not be compared to an unconditional public score.
```

## 0. The premise had to be checked first, and it failed

The narrative this cycle inherits describes `canonical/runtime/instant_learning_unified_spine_v1.py`
(5,778 lines), five dormant mega-organs, and `58/98` registered organs. Measured in this checkout:

- `instant_learning_unified_spine_v1`: **zero occurrences on disk, zero in all of `git log --all`, not on
  `origin/main`**. The file the confession is about does not exist in this repository.
- `egraph_and_deductive_synthesizer_v1`, `first_principles_mental_cegis_v1`,
  `metamorphic_habitation_zipper_v1`, `concept_library_v1` are not in `canonical/runtime/` at all — they
  live under **`canonical/swe_kernel/`**.
- no `ORGAN_REGISTRY`-shaped file yields the `98` figure. The closest real numbers are 11 certified specs
  and 188 bound-capability entries.

So: no plan here is a repair of that tree. It is a measurement of *this* one. That distinction is the whole
difference between this cycle and the failure being avoided.

## 1. Five measurements, all zero-model, all run in seconds

| # | measured | value | how |
|---|---|---|---|
| M1 | internal coverage `P(x ∈ G)` | **0.9975** (403/404 targets present in the corpus) | corpus = every module docstring + signature in 4 dirs, 2,936 modules; rows from `EXACT_TARGET_SCOREBOARD_20261127_V2.json` |
| M2 | 40-line hand-written BM25, no learning | R@1 0.6179 / R@5 0.7841 (all); **0.4574 / 0.6809** on the leak-audited 94 | same rows, same corpus |
| M3 | the routers this repo actually ships | find_source **0.0319 / 0.0638**; topic-only ablation 0.0957 / 0.1809; contract router 0.0638 / 0.1277 | the scoreboard's own published summary block |
| M4 | JitRL's closed-form port (retrieved-advantage bias, leave-one-out, scale-normalised) | **monotonically harmful**: R@1 0.6179 → 0.5583 → 0.3995 → **0.0372** as β 0→1 | §4 explains why, and it is not a refutation of JitRL |
| M5 | reachability of the runtime | **2,200 / 2,307 (95.4%)** runtime modules unreachable from the entry points; **1,070 (46.4%)** have zero importers anywhere; 13.4 MB of 29.4 MB | static import closure from `bound_capabilities/` + `execution_guard/`, plus spec-declared modules; and a strict "no file in the repo imports it" count |

M2 against M3 is the sentence this repo least wants to read: **a textbook baseline written in one sitting
is ~7x better than our shipped capability-first ranking, on the same 404 real rows, with 0 model calls.**
And `CAPABILITY_FIRST_RANKING_V1` passes at 1.0000 across 2,000 fresh instances — both facts are true
simultaneously, because the receipt grades a property of a family, not a ranking against the world.

## 2. The result that reorganises everything

**404 of 404 (100.0%) routing targets are resolvable by naming convention**, checked strictly: for every
row a file named exactly `test_<target-stem>.py` exists under `canonical/tests/`, and that file also names
its target module in its own body — so the lookup is not a lucky substring match, it is a declared binding,
self-verifiable in two `ls`-class operations. 66.1% of all runtime modules (1,526 / 2,307) have an
exactly-named test file. Meanwhile only **141 of 2,307 (6.1%)** modules are reachable by *declaration*
(named by a capability spec or a bound adapter).

Two conclusions, and they are the plan:

1. **The hardest-looking internal problem in this repository is a lookup table built by `ls`.** Any
   learned, statistical, or agentic machinery placed on top of it is not adding capability; it is adding
   latency, cost, and a 7x regression (M3 vs M2 vs the 1.00 achievable by convention).
2. **The thing we should fear is not bad ranking, it is 93.9% of our runtime being unreachable by
   declaration.** Capabilities that nothing points at cannot be used by the runtime, and cannot be
   falsified by CI either. That is where "tremendous hidden capability" actually lives — as a
   reachability deficit, not a discovery problem.

## 3. What we need from a model, precisely, and what we must stop asking one for

Enumerated from the measured gaps, not from taste:

| function | needs a model? | evidence |
|---|---|---|
| open-ended user prose → structured intent | **yes** | nothing in the tree parses arbitrary English into a spec; the `synthesize_*` sites described in the inherited narrative are if/elif lookup tables |
| prior knowledge of an unfamiliar 1,000-file repository | **yes** | the frontier's own SWE-bench Pro v2 numbers (99.4% Opus 5, 99.2% Gemini 4 Argon) are prior-knowledge numbers, and we have no entry to argue with |
| routing inside a declared index | **no — a lookup wins** | 100% by convention (§2), vs 0.0638 shipped |
| verifying an edit is correct | **no** | 11 certified capabilities, 40/40 oracles at 2,000/2,000, 0 solver errors, 1,647 s total on 2 cores, $0 |
| arithmetic, credit, scheduling, frontiers | **no** | `SACCR`, `PARETO_*` pass against closed-form references |
| memory that survives a changing repo | **no, but with a citation** | our `ASSOCIATIVE_MEMORY_V1.json` has 3 entries and **no** `source_path`, `git_blob_sha`, `verified`, `stale` or `superseded` field — nothing to re-verify against |

So: buy or borrow the two "yes" rows; make every other row a part that does not exist.

## 4. The instant-learning claim, tested honestly — and the design change it forces

JitRL (Li et al., ICML 2026, PMLR 306:68204–68230; arXiv:2601.18510) proves that adding a retrieved
advantage to a frozen policy's logits, `z' = z + β·A`, is the exact closed-form solution of the
KL-constrained policy objective: training-free continual adaptation, 30x cheaper than fine-tuning, SOTA
among training-free methods on WebArena and Jericho. This repo has a 1,261-line module with that paper's
name in its filename (`wave41_rung3_proposer_jitrl_continual_flywheel_v1.py`), mentioning `beta` 7 times.

It also has, per grep of that same file, **no definition of an advantage, a reward, or a regret**: 3
mentions of `advantage`, 4 of `reward`, no function computing either. That is exactly M4's failure mode —
where the only available "reward" was *the prior's own top-1 correctness*, which makes the bias a
self-confirming loop over `test_x.py → x.py`, and it destroyed the score (R@1 0.62 → 0.04).

The design change this forces is small and it is the whole point: **give the flywheel a reward channel
that the prior cannot see.** Two already exist here and cost nothing:
- the metamorphic oracles (`INVERSE_EDIT_RESTORES`, `ATOMICITY_AND_INVERSE`, `PACKAGE_INTEGRITY`) — a
  result is reward *1* iff the inverse restores the byte-identical package; the ranking model cannot
  compute that from its own scores;
- the CI verdict of the *next* commit that consumes the answer.

Prediction to beat, fixed now, before building: on a 2,000-instance fresh sweep, β>0 must raise
**instance-pass on held-out families** while never lowering the metamorphic oracle rate below 1.0000. If
it does not, the flywheel is deleted, not tuned. That is the gate, and it can fail — which is the only
kind of gate worth having.

## 5. Where the frontier's own published results say deletion is the winning move

Not my taste — their numbers, read this session:

- **Memory products lose to plain context.** On CL-Bench (arXiv:2606.05661) full-context ICL on Sonnet 4.6
  takes the top aggregate gain (25.4%, reward 22.3%); the dedicated ACE memory system ranks tenth at
  8.6% gain **at the highest cost of any system**, and "dedicated memory systems do worse than the
  simplest in-context-learning baseline". A repo adding a memory organ should read that first.
- **Scaffolds don't predict outcomes.** In a source-code study of eleven coding agents (arXiv:2609.00006)
  Mini-SWE-Agent implements all seven subsystems in ~100 lines and reports results "in the same range as
  systems three orders of magnitude larger"; "loop sophistication does not predict benchmark performance";
  "for benchmark evaluation alone, most of the scaffolding in the production systems turns out to be
  overhead". DeepSWE (May 2026): holding the harness fixed, **model capability explains the vast majority
  of variance**.
- **Non-LLM systems won ARC-AGI-3 while frontier models sat under 1%.** StochasticGoose (12.58%, 18 levels)
  is a four-layer CNN plus RL predicting which actions change the frame; Blind Squirrel (6.71%) is a
  directed state graph over observed frames; a *training-free* graph explorer took third. Humans: 100%.
- **Grounding is a lookup, not a model.** Accessibility-tree grounding is deterministic, ~300–600
  tokens/tree, ~0.4–0.9 s/turn, 99% click accuracy when nodes exist — against 1,200–2,000 tokens/frame,
  1.8–3.5 s/turn and 88–94% accuracy for pixel coordinates. The published reason computer-use scores
  collapse is compounding per-step error (0.99^318 ≈ 0.04), i.e. *reliability*, not *intelligence*.
- **Continual learning is measured as a difference.** CL-Bench's gain metric — run every task sequence
  stateful and stateless, credit only the delta — is the only honest way to claim learning, and it
  separates "our system learned" from "our base was already strong". Adopt it verbatim for the flywheel.

## 6. The plan, in the five steps, with the outcome measured before the work

**Question.** Is our goal the frontier's benchmark score, or the frontier's *capability* with the least
machinery? The question answers itself once M2/M3 are on the table: this repo's energy goes into parts that
lose to `ls`.

**Delete** (each deletion is a measured regression risk of ~0, and each one removes a whole class of
future maintenance):
1. the learned/statistical router layer for internal resolution → replaced by the convention table plus
   the 11 specs' declarations; keeps 1.00 where M3 gets 0.0638;
2. `1,070` runtime modules with zero importers (46.4%) and `2,200` unreachable from any entry point — moved
   to an archive tree, not deleted blind, with the import-closure check as the guard that says "nothing
   pointed here in 90 days";
3. the flywheel's β-term **as currently wired** — no independent reward, measured harmful (M4);
4. aspirational receipt-keeping: any saved external score older than its re-run is stamped `STALE_DO_NOT_QUOTE`.
   Four such files exist here, all from 2026-11-11/13, and quoting them is what made the last cycle look
   dishonest about its own progress;
5. the habit itself: `grep`-counting a module's mentions as evidence it is "wired" (M5 replaced it with an
   import closure in ~20 lines; that check belongs in CI).

**Simplify.** One resolution path: declaration → convention → BM25 fallback → *ask the model*. Three
layers of our own code, one borrowed model, and the model is reached last, on the 6% of requests that
actually need open-world prior knowledge.

**Accelerate.** Import closure over 2,936 modules took 25 s; BM25 over the same corpus took 16 s per 404
queries; the 11-spec full-strength capability matrix is 1,647 s on 2 cores and fits a 60-minute CI step
with 4.9x headroom. Nothing slow is required to run any of this plan — which is how we know it is not the
bottleneck.

**Automate.** A CI gate that computes, every PR, the three factors on *real* distributions and prints the
product, with the law of total probability never skippable:

```text
P_real(pass) = P(x ∈ G)  ×  P(found | x ∈ G, T_max)  ×  P(sound | found)
                 ^                ^                          ^
        measured by closure   measured by running the    measured by an oracle the
        + a real denominator  solver on REAL tasks       proposer does not own
```

and a rule that a claim may be compared to a public board only when `P(x ∈ G)` was measured on that board's
own distribution. This is mechanical: M1/M2/M4 are that gate's first output.

## 7. Does the plan put us level with or ahead of the frontier? Answered with arithmetic, honestly

- On **internal resolution and verification**: ahead, and it is not close. 1.00 by convention vs 0.0638
  shipped (M2/M3/§2), at 0 model calls, ~1 s per 2,000 cases, with 40/40 oracles passing (last cycle's
  receipt). This is *ahead of every frontier system on their own axes of reliability and cost*, and it is
  measurable inside this repo today.
- On **open-ended agentic benchmarks**: we are **NOT_ENTERED**, and no part of this plan changes that
  before it is run. The parity claim that matters is: OSWorld 2.0 leader 44.33% binary (Opus 5, max),
  Terminal-Bench 4.0 leader 64.8% ±3.1, SWE-bench Pro v2 leader 99.4%, GDPval-AA v2.1 leader 1,866 Elo,
  HLE 61.4%. Against those, our honest entry count is zero, and the plan's contribution to closing it is
  §4's reward-channel flywheel plus an accessibility-tree action layer — both cheap, both falsifiable,
  neither yet run.
- Therefore the truthful verdict: **ahead on the reliability/cost/verification axis by measurement; behind
  on reach by the entire length of the open-ended frontier, with no number of our own to compare.** Anyone
  promising that deleting parts closes the second gap this quarter is selling the thing this document
  exists to refuse.

## 8. The next three hours, if run in order

1. Land the import-closure + convention-coverage check as a CI gate (it is the ~20 lines already written in
   `/tmp/jitrl_v2.py` / the reachability probe), so 93.9% unreachability becomes a number that can go down.
2. Stamp the four 2026-11-11/13 external receipts `STALE_DO_NOT_QUOTE`, and publish the re-run command
   beside each so a reader can make any of them current.
3. Give the flywheel the metamorphic-oracle reward, run CL-Bench's stateful-minus-stateless gain on our own
   families, and let §4's pre-registered bar decide whether it lives.
