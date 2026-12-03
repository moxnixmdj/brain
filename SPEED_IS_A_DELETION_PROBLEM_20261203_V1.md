# Speed is a deletion problem, not a size problem

**Round:** `SPEED_IS_A_DELETION_PROBLEM_20261203_V1`
**Date:** 2026-12-03 · **Branch:** `arena/66624543-brain` · **Base:** `d925f5bc`
**Authority: NONE.** Sandbox plan + fresh web research + fresh local measurements taken
this session. No capability is registered, no family flips, no scoreboard is edited,
`truth.achieved` is untouched. Every number below is either **MEASURED** (with the
command/receipt that produced it) or **ASSUMED** (with the experiment that will convert
it). Pre-action math authorizes actions; it never certifies outcomes. Certification is
always a re-run.

---

## 0. The one-sentence answer

We are not slow because our parts are slow — route is **0.05–1.8 ms**, `solve()` **~2.5 ms**,
one-shot learning **55 ms → 0.3 ms recall**, MEME bench **4.7 ms / 36 instances / $0.00**
(all MEASURED, §5) — we are slow because **72.3% of the indexed repository is unreachable
from the front door** (MEASURED, `FRONTIER_LEAPFROG_PLAN_20261126_V1.md` §9), because every
"wave" **adds parts instead of deleting walls** (wave39→wave54, 19 wave modules on disk), and
because our gates measured **conditional** accuracy and **stale** receipts instead of
**unconditional** accuracy on **this week's** re-runs. The fastest path to frontier-equal
capability is therefore a deletion program: auto-admit what already exists, delete the
template habit, make instant learning the default runtime loop, and let the math gate —
three factors, real distributions, blind splits — decide what is allowed to be built.
**No new general model. The model we were building is the compiled repository itself; it
just cannot reach 72% of itself.**

---

## 1. QUESTION — what is the thing we are actually building?

One sentence, from the owner's law: *the most advanced intelligence with the minimum of
things, at insane speed.* Mechanically, that is a **goal → verified-outcome machine** with
five irreducible stages — which `canonical/runtime/five_organ_kernel_v1.py` already names:

```
PERCEIVE & PARSE → KNOW & REMEMBER → INDUCE & SYNTHESIZE → VERIFY & ACT → COMPILE & CRYSTALLIZE
```

Every organ in the tree is an instance of one of those five stages. Nothing else in the
tree is a part; everything else is scaffolding, duplication, or measurement. The question
this plan answers is: **what is the shortest path from today's tree to a machine that runs
all five stages over all of its own code, at measured frontier-equal capability?**

---

## 2. Why we are slow — the diagnosis, measured (five causes)

| # | Cause | Evidence (all re-verifiable on this tree) |
|---|---|---|
| 1 | **Reachability, not capability.** 2,301 of 2,857 indexed modules (661,120 of 914,677 lines, **72.3%**) have no route from `solve()`. The five largest organs have **zero importers**: `goal_compiler.py` (7,554 ln), `live_brain_route_admission_v1.py` (7,292), `astra_runtime.py` (7,780), `reverse_tomography_algebra_v1.py` (6,712), `meta_circular_organ_graph_v1.py` (5,175). Promotion ledger: **31/849 callable (3.7%)**. Hidden census: **628 hidden executables**, 1,197 CLI surfaces. | `FRONTIER_LEAPFROG_PLAN_20261126_V1.md` §9–10; `canonical/capabilities/hidden/HIDDEN_CAPABILITY_CENSUS_V1.json` |
| 2 | **The wave process adds parts.** 19 `wave*` modules (wave39→wave54) across `runtime/` and `swe_kernel/`; each phase synthesized the previous phase's organs into a new synthesizer instead of wiring them behind one door. Governance caps (+3 capabilities/PR, +40 receipts/PR) slow the *wrong* direction: growth. | `ls canonical/runtime canonical/swe_kernel \| grep ^wave` |
| 3 | **Measurement discipline failures.** The four Phase-11 bugs (conditional-vs-unconditional math; hardcoded templates disguised as compilers; circular validation; import-counting as "wiring") plus quoting **Nov 11–13 receipts as current** while the tree moved. The repo's own latest round names the meta-failure: *"A check that nobody runs is a check that cannot be wrong."* | owner's Phase-11 post-mortem; `A_CHECK_THAT_NOBODY_RUNS_..._20261203_V1.md` |
| 4 | **Aspirational design against contaminated metrics.** Designing toward the 79.2% SWE-bench-Verified leaderboard number means optimizing against a metric that is **60.83% solution-leaked and 47.93% plausible-patch-inflated** (MEASURED, SWE-Bench+, §10). A benchmark's only job is to tell us where we are; steering by it is how `0/10` hides behind `122/122`. | `openreview.net/forum?id=R40rS2afQ3` |
| 5 | **"We need a model" as the default answer to every gap.** Violates the law at the largest possible scale. §7 answers the model question properly: decompose what models provide, map each term to an existing organ or a deletion, and only then consider the *smallest* learned component — earned by measurement, never assumed. | this plan, §7 |

**What is NOT the cause:** latency. Where the machine runs, it runs at µs–ms and $0.00.
The frontier pays $0.27–$0.86 *per solved task* and 891–2,366 s *per OSWorld task*
(MEASURED, §10). Our problem is that the machine rarely runs the right part.

---

## 3. DELETE — the parts list (the first acceleration is subtraction)

Each deletion is a mechanism that makes a whole class of future slowness impossible:

| Delete | Replacement (already exists) | What the deletion buys |
|---|---|---|
| **Task-specific templates** (`if "csv" in low`-style branches; any rule that solves one named task) | Compositional grammar: ~15 algebraic primitives, anti-unification (Plotkin/LGG), typed observational-equivalence synthesis → `O(B^d)` coverage from `O(K)` branches | Coverage grows with *experience*, not with headcount of `elif` |
| **The manual thin-adapter backlog** (641 SOURCE_ONLY rows "two per PR") | Auto-admission pipeline: census extracts `declared_inputs`/`declared_result_fields`/entrypoint (it already does — `HIDDEN_CAPABILITY_CENSUS_V1.json`), `capability_bus_v1` admits by *executed* `self_check()` | The backlog class is deleted, not drained. Wiring becomes a compile-time artifact |
| **The wave process** (no more `waveNN_MM_*` synthesizers) | One runtime loop (§4); new capability = new *organ behind the bus*, nothing else | Ends the duplicate-mechanism ratchet |
| **Stale receipts as claims** (anything not re-run within the week) | Every claim cites a receipt re-run this week; Step 0 regenerates the baseline (§11) | Kills the "old data quoted as current" failure forever |
| **Pixels as the default computer-use path** | Structure-first: CLI/CDP/a11y grammar (`INTERFACE_ACTION_GRAMMAR`, `universal_computer_agent_v1`), GUI fallback only | Frontier measurement: planning/reflection/judging is **76–96% of computer-use latency**; CLI actions are **40–55%** of real actions. Deletion of the perceptual stack deletes most of the latency (§10) |
| **"Build a model" as the answer** | §7's build/obtain/delete table; default verdict is **no model** | K3=0 stays structural, not aspirational |
| **Import-counting as evidence of wiring** | Admission = executed `self_check()` + structured receipt; coverage = measured `P(x∈G)` on blind splits | The Phase-11 mistake #4 becomes unmakeable |

---

## 4. SIMPLIFY — one runtime, one model artifact

Seven things, all of which **already exist as organs**; the only new code is glue and a
measurement harness (the "no new parts" property):

| Slot | The one organ that owns it | Status |
|---|---|---|
| Front door | `brain_unified_model_v1.py` (7,584 ln) — `route`/`solve`, fail-closed | LIVE (measured this session: model loads in 96 ms; warm route 0.05–0.12 ms) |
| Router | structure-first routing in the same file + `goal_compiler.py` | LIVE, but `goal_compiler` has **zero importers** → bridge it |
| Executor cascade | `fast_cascade_orchestrator_v1.py` (Rung 0 <100 µs lookup → Rung 3 CoW-zygote repair) | LIVE |
| Verifier | fail-closed gates + witness receipts + independent re-run (`verify_brain_unified_model_v1.py`, 38/38 as of Nov 26) | LIVE |
| Memory | `VerificationFirstMemoryBus` (`canonical_memory_crystallizer_v1.py`, 2,269 ln): T0–T4 timescales, `sleep_consolidate()`, `forget_skill()` O(1) exact | WIRED Nov 26, reachable |
| Learning loop | `SOLVE_OR_LEARN` mode + `instant_one_shot_learning_v1` + `instant_world_skill_organ_v1` + `jit_knowledge_v1` | Mode exists; **must become the default** (§8) |
| Artifact | `BRAIN_UNIFIED_MODEL_V1.json` — deterministic, digest-addressable, **0 weights** (MEASURED this session: 462 capabilities, 270 engine rows, 18 skills, 786 knowledge entries, 14.4 MB, loads in 96 ms) | LIVE; recompile after this document lands (root `*.md` feeds `KNOWLEDGE_GLOBS`) |

**The dormant mega-engines get bridges, not rewrites** — each one descriptor + bus
admission, admitted only when its `self_check()` executes:
`universal_computer_agent_v1` (4,401 ln; needs a callable bridge mapping a declarative
environment spec onto `snapshot_fn/step_fn/reset_fn/goal_predicate` — the Nov 26 audit
correctly refused to fake this route), `first_principles_mental_cegis_v1`,
`metamorphic_habitation_zipper_v1`, `egraph_and_deductive_synthesizer_v1`,
`concept_library_v1`, `futamura_leapfrog_kernel_v1`, `meta_circular_organ_graph_v1`.
Seven bridges ≈ a few hundred lines of glue total. That is the entire "unification" work:
**the unification was never missing a runtime; it was missing 72% of its own reach.**

---

## 5. ACCELERATE — the milliseconds already exist; four numbers must move

MEASURED this session and last (commands in §11, receipts to be regenerated):

| Path | Latency | Source |
|---|---|---|
| Compiled-model load (14.4 MB) | 96 ms | this session |
| `open_model()` cold | 337 ms | this session |
| `route()` cold / warm | 1.76 / **0.049–0.116 ms** | this session (5 frontier goals) |
| `solve()` on a capability / harvested fallback | 2.42 / 0.68 ms | Nov 26 audit §8.6 |
| One-shot learn → recall | **55 ms → 0.3 ms** | `CAPABILITY_VS_FRONTIER_20261126.md` axis 11 |
| MEME dependency-memory bench | **4.679 ms / 36 instances / 0 model calls / 36 passed** | `MEME_PROTOCOL_BENCH_V1_SCORECARD_20261126.json` |
| Crystallized-rule replay on unseen isomorphic tasks | <50 µs (claimed in organ docstring — **must be re-measured on a blind split before any claim**) | `futamura_leapfrog_kernel_v1.py` |

Latency is not the lever. **The four numbers that decide frontier-equality are:**

| # | Number | Today (MEASURED) | Target |
|---|---|---|---|
| A | Unseen-kind repair | **0/7** verified | >0 with `P(sound)=1.0`, on blind split |
| B | Multi-line edit ceiling of the instant learner | **4.81%** | composition with anti-unification lifts it; measured on blind split |
| C | Memory-store contribution on repair | **0** (store-vs-empty ablation identical) | store ≥ empty on blind items |
| D | External episodes scored end-to-end | **0** (axes 2–5, 15 are forfeits, not comparisons) | ≥1 published unedited harness run |

Every step in §11 exists to move A–D or the reachability terms that feed them.

---

## 6. AUTOMATE — the admission pipeline deletes the adapter backlog

```
compile → census (AST: entrypoint, declared_inputs, declared_result_fields, triggers)
        → capability_bus self_check() EXECUTION (≤5 s, ADMITTED / UNVERIFIED / IMPORT_FAILED)
        → descriptor generation for admitted surfaces only
        → route + receipt on every solve
```

- The census **already extracts** the contract metadata (§3); the bus **already** admits by
  executed proof; the harvested runtime **already executes** admitted surfaces with
  `admitted: false` and zero credit until independently re-run. The automation is composing
  these three — no new mechanism.
- Acceptance is **not** "N organs wired." Acceptance is: (i) newly routed goals *execute and
  return structured receipts*, (ii) measured `P(x∈G)` on the blind split rises, (iii)
  UNVERIFIED rows stay visible as backlog data. Import counts are inadmissible as evidence
  (Phase-11 mistake #4, now structurally impossible).
- This respects AGENTS.md: nothing registers itself; promotion still needs receipts +
  independent verification; the pipeline produces *candidates and measurements*, not claims.

---

## 7. The model question, answered — what we need from "an AI model", term by term

Decompose what a frontier model provides into the five terms this machine actually needs,
and give each a build/obtain/delete verdict. **The law applies to parameters too: the best
parameter is no parameter.**

| Term | What it is for | Existing organ that covers it | Verdict |
|---|---|---|---|
| 1. Open-domain NL goal understanding | parse arbitrary task sentences | `semantic_fm_jit_organ_v1` (DRT + morphology + FM-index, zero weights), `goal_compiler`, `compile_contract` | **NO MODEL.** Measure phrasing coverage on held-out sentences; expand morphology/JIT, not weights |
| 2. World knowledge | facts the machine does not have | `jit_knowledge_v1` — multi-source completeness gate, github/pypi/npm **proven reachable from this sandbox**, earned source ordering | **NO MODEL.** Fetch → verify → use → keep receipt. One source may never conclude |
| 3. Code-edit prior for unseen kinds | the deepest structural loss (0/7) | compositional synthesis + anti-unification + crystallized replay (§8) | **DEFER, then maybe smallest-possible.** If Step-0/Step-3 measurement shows synthesis coverage short, build a **≤10–50M edit-kind/reranker specialist** trained *only* on the repo's own corpora (`systematic_edit_corpus_v1.jsonl` 393 real diffs, quixbugs, retained fixtures). Gate: must beat the symbolic prior on the blind split or be **deleted**. Never a generalist |
| 4. Visual grounding | pixels | structure-first path (§3 deletion) | **NO MODEL** while the environment offers a tree/CLI. Pixels are the last-resort fallback, and the fallback is measured, not assumed |
| 5. Candidate ranking / search guidance | pruning huge synthesis spaces | `AstDiscrTree` skill lookup, Rubin `(WITH−WITHOUT)` rent, BM25 code localizer, e-graph synthesizer | **NO MODEL** until measured search-budget failures dominate (Step-3 telemetry decides) |

**The uncomfortable finding:** the "next-level new model with the least of everything" the
owner described **already exists as an artifact** — `BRAIN_UNIFIED_MODEL_V1.json`: 462
capabilities, 270 engine rows, 786 knowledge entries, 1,729+ routing tokens, **0 stored
parameters**, $0 to run, deterministic bytes, digest-addressable. It is the most advanced,
most capable, least-of-everything model in this tree. Its defect is not capacity; it is
that 72% of the tree it was compiled from cannot reach it. **Training a new weight tensor
would be adding a part where a reachability fix was the answer.** If a learned component is
ever justified, §7-term-3 defines the only shape it may have, and the math gate (§9) decides
whether it survives.

---

## 8. Instant learning + JIT knowledge — the underused breakthrough, and how it compounds

This is the asset the plan exists to exploit. What is MEASURED today:

- **Permanence:** one experience → permanent procedure; 55 ms learn → 0.3 ms recall;
  negative control refuses (axis 11, split: us on mechanism, frontier on scale).
- **Continual, without forgetting:** `instant_world_skill_organ_v1` — L#_box partial
  apartness learning, SL^λ register automata over unbounded data, active programmatic world
  model (probe → induce → plan in simulator → interrupt on prediction mismatch), PFSM skill
  library with MDL compaction and <60% drift quarantine + re-induction.
- **Memory OS stricter than the frontier's:** `VerificationFirstMemoryBus` — CDCL nogood
  clauses for conflicts, Tier-0 skills only if verified, **O(1) exact selective unlearning
  with zero collateral damage**, `sleep_consolidate()`.
- **JIT knowledge with an anti-extrapolation gate:** resolve() must gather *independent*
  sources and pass completeness before anything is "known"; source order is earned by
  experience, never fixed.
- **Crystallization:** every verified win compiles to an α-normalized parameterized
  rewrite rule; generalized replay on isomorphic tasks (<50 µs claimed, must be blind-
  re-measured); sleep consolidation with anti-unification MDL + Rubin rent GC.

**The compounding loop the frontier cannot copy at $0** (make this the default runtime):

```
solve → episode → credit assignment → one-shot rule (55 ms, permanent)
      → crystallize to parameterized class (<50 µs replay on isomorphs)
      → sleep-consolidate during idle → expire rules whose world-fingerprint changed
      → JIT-acquire any knowledge gap at the moment of refusal ($0, proven reachable)
```

Frontier contrast, all MEASURED this week (§10): SEAL pays **30–45 s per self-edit** and is
a correctness technique, not a speed technique; TTT needs an **8B model** and gradient steps
to reach 53.0% on ARC (61.9% only when *ensembled with program synthesis* — the frontier
is converging on half our architecture); Letta's sleep-time compute buys **5× test-time
compute reduction** with a second model; Zep invalidates-don't-delete because exact
forgetting is hard. Ours: 55 ms, zero gradients, exact O(1) forgetting, no second model.
**The unusual move is not to copy any of them. It is to make the 55 ms loop the default
path of every solve, so the capability curve grows per-episode instead of per-corpus —
while theirs grows per-dollar.** The owner's instinct is right and the repo's own ablation
is the receipt that it is underused: store-contribution **0** (number C) means the learning
loop is wired but not yet *load-bearing*. Step 4 flips that or quarantines it.

**Known honest limits (kept visible, from the repo's own measurements):** instant learning
makes an action permanent; it does not *produce* the action (`WHAT_INSTANT_LEARNING_CANNOT_DO`,
the decide-the-command boundary); n=1 environments so far (the held-out transfer test —
learn on env A, verify on env B — has never been run and is Step 2's companion); the
4.81% multi-line ceiling. The plan attacks exactly these, in this order, because they are
the difference between a mechanism and a capability.

---

## 9. The pre-action math gate — three factors, real distributions, iteration log

### 9.1 The gate (replaces the Phase-11 one-factor gate permanently)

For a real, unmodified task distribution 𝒟 (not our design examples):

```
P_real(pass) = P(x∈G)          grammar/coverage reach on 𝒟, measured
             × P(found | x∈G, T_max)   reachability inside the time budget, measured
             × P(sound | found)        verifier soundness, measured by independent re-run
```

Three hard rules, enforced mechanically:

1. **Unconditional only.** `P(x∈G)` is measured on all of 𝒟, never on the in-family subset.
   The Phase-11 bug (treating `P(x∈F)≈1` on 10 hand-matched probes) is inadmissible.
2. **No circular validation.** 𝒟 = real tasks already on disk + a **blind split** drawn
   outside every design example, with the design/blind exclusion recorded (the repo already
   practices this: `held_out_transfer_v1.json` carries an `excluded_as_design` list —
   extend it, don't reinvent it). Sibling-bucket probes are admissible only as bug checks,
   never as generalization evidence.
3. **Admission ≠ coverage.** Wiring counts (organs, imports, routes) may not enter the
   product. Only measured `P(x∈G)` on 𝒟 may.

### 9.2 The target distribution and the parity reference (honest operationalization)

- **𝒟 on-disk (MEASURED present):** `retained_repair_projects_v1` (boltons/itsdangerous/
  more-itertools), `historical_repair_projects_v1` (bits_capacity, unit_boundary,
  ichunked_zero, chunked_even_zero), quixbugs measure tools, `systematic_edit_corpus_v1.jsonl`
  (393 real diffs → split 70 design / 30 blind, recorded), `tree_sitter_swe` (5 languages),
  MEME bench (36 instances).
- **Parity reference (the frontier as it actually is, not as leaderboards report it):**
  SWE-Bench+ re-scoring shows the Verified-class frontier drops **51.7% → 25.9%** once
  60.83% leaked and 47.93% plausible-patch tasks are removed (MEASURED, §10). The gate
  target is therefore: **`P_real ≥ 0.259` on a Verified-class repair distribution with
  `P(sound) = 1.0` (zero plausible patches by construction — every pass re-executed
  independently).** "Equal or better" includes the soundness axis, where the frontier
  measurably fails and we structurally cannot: a plausible patch is a pass without a
  witness, and this tree admits no witness-less passes.
- Claiming parity against the *raw* 79.2% leaderboard is explicitly **out of scope by
  design** — steering toward a 60%-contaminated metric is the aspirational-design error
  (§2.4) in its purest form.

### 9.3 Iteration log (the plan was changed until the math passed — here is the arithmetic)

Let `q = P(x∈G)`, `f = P(found | x∈G, T_max)`, `s = P(sound | found)`. Target: `q·f·s ≥ 0.259`.

**Iteration 1 — "add templates + wire more organs" (the Phase-11 shape).**
`q` grows `O(K)` in template count K; on the blind split the template family's reach
measured **0/10 → q ≈ 0.0** outside 𝓕. `0.0 × anything < 0.259`. Also violates DELETE.
**REJECTED — and now unmakeable: rule 1 measures unconditional reach; templates cannot
enter the product at all.**

**Iteration 2 — "reachability only" (auto-admission, §6).**
Admits 628 hidden + 641 source-only surfaces. But admission raises the *candidate set*,
not the *grammar*: on repair-class 𝒟, the executably-present machinery covers the four
historical fixes (4/4 MEASURED) and fails unseen kinds (0/7 MEASURED) → conservative
`q ≈ 0.2–0.4`, `f ≈ 0.8` in-family, `s = 1.0`. Midpoint: `0.3 × 0.8 × 1.0 = 0.24 < 0.259`.
**FAILS at the margin — revised, not celebrated.** (This is the gate working: Iteration 2
would have been the Phase-11 `7/7` lie.)

**Iteration 3 — "reachability × compositional synthesis × the learning loop" (THIS PLAN).**
Add: anti-unification + typed OE synthesis (converts each verified repair into a
parameterized *class*, so q is no longer static — it grows per-episode at 55 ms), the
SOLVE_OR_LEARN default (moves number C), abstain→JIT-acquire→retry (converts refusals on
fetchable knowledge into acquisitions), and <50 µs crystallized replay inside T_max (moves
f up on the second encounter of every kind seen).
Pre-action estimate: `q ≈ 0.6` (ASSUMED — Step 0 measures it on the blind split),
`f ≈ 0.6` (ASSUMED — Step 3 telemetry measures search-budget reach), `s = 1.0` (MEASURED
mechanism: fail-closed + witness + independent re-run; 38/38 verifier gates).
`0.6 × 0.6 × 1.0 = 0.36 ≥ 0.259` → **PASSES pre-action, with a kill criterion:**
if Step 0/Step 3 measurement yields `q < 0.43` (at `f=0.6, s=1.0`), the gate FAILS and no
parity claim, no parity-shaped code, and no template may be written until the grammar is
expanded and re-measured. The gate is re-run after every step with measured values; a step
that does not move the measured product toward the target is deleted, per the law.

**What the math may never do:** declare an outcome. `0.36` is an *authorization*, with
`q` and `f` labeled ASSUMED until Steps 0/3 convert them. If the blind re-runs come in
lower, the document that records them is the deliverable — that is the entire point of
"A check that nobody runs is a check that cannot be wrong."

---

## 10. Fresh web research — searched 2026-12-03, under the real names

**Coding agents / SWE.** Verified-class SOTA: Claude Opus 4.5 + Live-SWE-agent **79.2%**
at $0.86/task; Gemini 3 Pro 77.4%; Verdent 76.1–81.2% with *no* leaderboard tuning;
a 4-role team (manager/researcher/engineer/reviewer) on GPT-5-medium hits **72.2%** —
*structure beats model size* ([live-swe-agent.github.io](https://live-swe-agent.github.io/),
[verdent.ai](https://www.verdent.ai/blog/swe-bench-verified-technical-report),
[dev.to](https://dev.to/nikita_benkovich_eb86e54d/coding-agent-teams-outperform-solo-agents-722-on-swe-bench-verified-4of5)).
Same model, three scaffolds → 50.2–55.4% spread: **the scaffold is the capability**
([agentmarketcap.ai](https://agentmarketcap.ai/blog/2026/04/06/swe-bench-explained-why-it-matters-coding-agent-rankings)).
Minimal-toolset ablation (bash/read/write/edit only) ≈ full toolkit: the benchmarks reward
the wrong thing ([verdent.ai](https://www.verdent.ai/blog/swe-bench-verified-technical-report)).
SWE-bench Pro (1,865 tasks, 41 repos, ≥10-line changes): top **45.8%** Sonnet 4.5;
early-2026 tops 45–57% ([live-swe-agent.github.io](https://live-swe-agent.github.io/)).
**The contamination result that redefines our gate:** SWE-Bench+ finds **60.83%** of
resolved issues solution-leaked and **47.93%** resolved only via weak tests ("plausible
patches"); cleaned, Verified drops **51.7% → 25.9%** ([openreview](https://openreview.net/forum?id=R40rS2afQ3)).

**Instant / test-time learning.** TTT few-shot (Akyürek et al., ICML 2025,
[arXiv 2411.07279](https://arxiv.org/abs/2411.07279)): **53.0% on ARC with an 8B model,
61.9% only when ensembled with program synthesis** — matching human performance; +20–50 pp
exactly on structural-rule tasks (Dyck languages). TT-SI
([arXiv 2510.07841](https://www.alphaxiv.org/abs/2510.07841)): uncertainty-flagged
self-generated data + per-instance LoRA that **resets after every input** (forgetting
avoided by construction) → +5.48% avg, 68× less data than SFT. TTA via environment
interaction ([arXiv 2511.04847](https://arxiv.org/abs/2511.04847)): **dynamics grounding —
persona-driven probing to learn causal dynamics before task execution — lifts WebArena
multi-site 2% → 23%**. That is, verbatim, our `ActiveProgrammaticWorldModel`
(probe → induce transition rules → plan in simulator → interrupt on mismatch), which the
frontier is now rebuilding *with gradients and an 8B model*.

**Computer use.** Mid-2025 SOTA 34.5% (Agent S2) → Agent S3 **72.6%** (100-step OSWorld,
Behavior-Judge ensemble of GPT-5 + Opus 4.5) above human 72.36%, at 35 LLM calls / 891 s
per task ([arXiv 2510.02250](https://arxiv.org/html/2510.02250)). OSWorld-Verified is now
**86.1%** (Qwen3.8-Max) / 85.4% (Claude Mythos Preview) — the benchmark's own authors say
it "stopped measuring the problem"; **OSWorld 2.0** (2026-06-26): 108 long-horizon
workflows, 7 professional domains, median human time 1.6 h, **318 average tool calls**;
long-horizon ≈ 44.3% binary, ~2/5 strict ([o-mega.ai](https://o-mega.ai/articles/the-2025-2026-guide-to-ai-computer-use-benchmarks-and-top-ai-agents)).
Repo-side corroboration: planning/reflection/judging = **76–96% of task latency**; a11y
trees cost 3–26 s per generation. The winning move is *fewer planning calls and structured
verbs* — a deletion strategy, which is why it fits the law and most vendors' incentives do not.

**Memory / continual.** Consensus: **"a memory system that only appends is now considered
broken."** Mem0: extract→reconcile (ADD/UPDATE/DELETE/NOOP). Zep/Graphiti: bi-temporal
validity windows, invalidate-don't-delete. Letta sleep-time compute
([arXiv 2504.13171](https://arxiv.org/abs/2504.13171)): a second agent edits core memory
while idle → **~5× less test-time compute** at equal accuracy, +13–18% on stateful
benchmarks, 2.5× cost amortization — and its own paper concedes it fails when queries are
unpredictable ([aiagentmemory.org](https://aiagentmemory.org/articles/memory-consolidation-ai-agents/),
[digitalapplied.com](https://www.digitalapplied.com/blog/open-source-agent-memory-mem0-letta-zep-compared),
[dev.to](https://dev.to/izgorodin/what-is-memory-consolidation-in-long-term-ai-memory-systems-2j8e)).
Our bus already implements the stricter version (CDCL nogoods, verified-only Tier-0, O(1)
exact unlearning, sleep consolidation) — and our own ablation says it currently contributes
**nothing** to repair (number C). The research says the design is right; the ablation says
it is not yet load-bearing. Step 4 resolves which.

**Convergence, stated plainly:** the frontier in 2025–26 is independently rebuilding our
architecture — dynamics grounding ≈ our world-model organ; program-synthesis ensembles ≈
our zero-model synthesis + verification; sleep-time compute ≈ our `sleep_consolidate()`;
bi-temporal invalidation ≈ our DBSP bus + rule expiry; per-instance LoRA reset ≈ our
non-parametric permanence. They pay $/task, seconds/step, and 8B parameters for what we
measured at $0.00, milliseconds, and zero weights. **The gap is not architecture. The gap
is reach (72%), synthesis coverage on unseen kinds (0/7), and load-bearing memory (0).**
All three are addressed by deletion and measurement in §11 — none of them by a new model.

---

## 11. Execution sequence — fastest real lever first, acceptance + kill per step

Every step is independently shippable, reversible, and produces a receipt. No step
requires the next. Commands are run as-is from this tree; receipts land under
`canonical/verification/` with the week's date.

**Step 0 — Fresh baseline, no product code (hours).**
Regenerate every number this plan cites on today's tree: MEME bench, quixbugs measure
tools (`canonical/tools/quixbugs_*_measure_v1.py`), retained/historical fixture repairs
(the 4/4 pre→post re-run), route/solve latency (this session's harness), and build the
**blind split** from `systematic_edit_corpus_v1.jsonl` (393 diffs; 70/30; record the
`excluded_as_design` list the way `held_out_transfer_v1.json` does). Output: one receipt
JSON with `q_baseline`, `f_baseline`, `s_baseline` on 𝒟. **Acceptance:** every ASSUMED
label in §9.3 gets a MEASURED value or stays honestly labeled. **Kill:** none — this step
cannot be wrong, only slow.

**Step 1 — Auto-admission pipeline (§6) (1 day).**
Compose census → bus `self_check()` → descriptor generation → route. **Acceptance:**
≥50 newly routed goals *execute and return structured receipts* (not import counts);
measured `q` on the blind split rises; UNVERIFIED backlog stays visible. **Kill:** if bus
self-check rejects >90% of candidates, the census's contract extraction is wrong — fix
extraction; do not loosen admission.

**Step 2 — One scored external episode (1–2 days).**
Bridge `universal_computer_agent_v1`'s four callables to a declarative environment spec;
score **one** end-to-end episode on a CLI/Terminal-class task runnable in this sandbox
(and the held-out transfer test — learn on env A, verify on env B — as its companion).
**Acceptance:** one published-unedited harness run; forfeit axis becomes a measurement.
**Kill:** none — a scored failure is worth two unscored successes.

**Step 3 — Synthesis upgrade aimed at unseen kinds (2–3 days).**
General typed bottom-up OE synthesis + anti-unification parameterization + 2D DP tables +
recursive-descent prose→AST→CAS parsing, replacing template branches; crystallized replay
re-measured on the blind split. **Acceptance:** number A (0/7) and number B (4.81%) move
on the blind split with `s=1.0`; `q·f` product re-computed against §9.3's kill criterion
(`q ≥ 0.43`). **Kill:** if `q < 0.43`, grammar expansion continues *before* any claim;
the §7-term-3 small specialist is evaluated **only here**, only against the symbolic
prior, and is deleted if it loses.

**Step 4 — SOLVE_OR_LEARN becomes the default + store-contribution ablation (1 day).**
Every solve writes an episode; sleep consolidation runs on idle; rule expiry by world
fingerprint; store-vs-empty ablation on **blind** items. **Acceptance:** number C flips
(store ≥ empty) or the memory bus is **quarantined from the hot path** (a deletion, and a
legitimate one). **Kill:** a store that cannot beat empty on blind items does not get to
sit on the hot path.

**Step 5 — Abstain → JIT-acquire → retry (hours).**
Wire `jit_knowledge_v1`'s completeness gate into the abstention path: one acquisition
attempt with independent sources before refusal. **Acceptance:** ≥1 refusal class converts
to an acquired, receipted answer; refusal vocabulary names the missing word (repo law).

**Step 6 — Re-run the gate; only then any claim.**
Recompute `q·f·s` with all-MEASURED values on 𝒟; compare against 0.259 with `s=1.0`.
The parity sentence — if it is earned — is written here, from these receipts, dated,
independent-verifier-named, or it is not written at all.

---

## 12. The mistake-avoidance ledger (each past error → the mechanism that makes it unmakeable)

| Past mistake | Mechanism in this plan |
|---|---|
| Conditional accuracy claimed as unconditional | §9.1 rule 1; the gate formula has no in-family subset term; Step 0 measures `q` on all of 𝒟 |
| Hardcoded templates disguised as compilers | §3 DELETE row 1; §9.1 rule 3; templates cannot enter the product; coverage must be `O(B^d)` compositional |
| Circular validation (siblings of coded buckets) | §9.1 rule 2; blind split with recorded `excluded_as_design`; sibling probes demoted to bug-checks |
| Import/wiring counts as coverage | §6 acceptance = executed receipts + measured `q`; §3 DELETE row 7 |
| Stale receipts quoted as current | §11 Step 0 regenerates everything; §3 DELETE row 4; claims cite week-fresh receipts only |
| Aspirational design against benchmarks | §9.2: the target is the *cleaned* frontier (25.9%) with soundness 1.0, never the contaminated 79.2%; benchmarks locate us, they do not steer us |
| "We need a model" as the default answer | §7: five terms, four NO-MODEL verdicts, one DEFER-with-kill-criterion; the compiled artifact *is* the model |
| Adding parts where deletion was the answer | §3 is the first work-stream; §9.3 Iteration 2 failed the gate and was revised instead of shipped |

---

## 13. What this plan does NOT do (by design)

- Does **not** train, download, or register a model. K3=0 stays structural.
- Does **not** promote any capability, flip any family, edit any scoreboard, or touch
  `truth.achieved` (AGENTS.md rules 2–5).
- Does **not** claim frontier parity anywhere in this document. §9.3's `0.36` is an
  authorization with two ASSUMED factors; the only parity sentence this tree will ever
  contain is the one Step 6 writes from measured receipts — or no sentence at all.
- Does **not** delete the 987 addressable-only source entry points: they stay
  non-executable until classified (the Nov 26 audit's honest residual, kept).
- Does **not** promise speed work: latency is already µs–ms where anything runs (§5).
  The speed being bought here is *time-to-capability*, not nanoseconds.

---

## 14. The shortest statement of all of it

> The machine is already fast, already free, and already mostly built.
> It is slow because most of itself cannot reach itself, because every wave added a part
> instead of deleting a wall, and because our gates counted what we hoped instead of
> measuring what is. So: delete the templates, automate the admission, make the 55 ms
> learning loop the default path of every solve, fetch what we do not know at the moment
> we do not know it, and let a three-factor gate on blind, real distributions decide —
> step by measured step — when, and only when, the sentence "equal to the frontier" is
> allowed to exist. The best part is no part. The fastest part is the part we delete.
