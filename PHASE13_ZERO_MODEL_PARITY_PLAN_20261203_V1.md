# Phase 13 — Zero-Model Frontier Parity: measured baseline, five-step plan, pre-action math

**Date:** 2026-12-03 · **Branch:** `arena/200ff8e8-brain` (base `d925f5bc`) · **Status:** measurement + plan.
**No solver code was changed this turn.** One new automation tool and three fresh receipts were produced.
Everything below that is a number was produced by *running* something today; everything that is an
assumption says so and carries a cheap experiment that converts it into a measurement before any
wiring happens.

---

## 0. The one-sentence answer

We are not slow at solving — today's live median is **0.6–25 s per task at $0 with zero model
calls** (frontier: 3–14 min and $0.08–$32 per task) — we were slow at *knowing it*: every previous
"parity" number came from in-family probes, stale saved receipts, or wiring counts, and today's
first non-circular measurement shows the truth: **1.00 on in-family tasks, 0.125 on a blind
split, with 3 of 4 blind "passes" falsified by hidden audits.** The smartest move now is not a
bigger model, not more templates, and not more benchmarks — it is to (1) keep the automated
three-factor gate as the only source of truth, (2) fix the two measured pathologies
(**unsound acceptance** and **grammar coverage**) by wiring the five dormant mega-engines that
already contain the fix, and (3) manufacture a fresh real-bug distribution (H2) from GitHub before
any parity word is spoken.

---

## 1. Why we were moving too slow — measured, not guessed

| # | Cause of slowness | Evidence (today) |
|---|---|---|
| 1 | **The truth loop was circular.** In-family probes and sibling tests validated that code had no bugs, not that it generalized. Phase 11's `122/122 PASS` preceded a real `0/10`. | Today: in-family H/RT/RC = **1.00**; blind B = **0.125**. Same solver, same hour. The gap *is* the slowness: every in-family win bought nothing because it was measured inside the template family. |
| 2 | **We built parts instead of generators.** Task-shaped branches grow `O(K)` with tasks; a compositional grammar grows `O(B^d)` with primitives. | Blind misses B4/B5/B6/B8 are all `OPEN__NO_VERIFIED_REPAIR_IN_BOUNDED_SEARCH` — the mutation space cannot express "add an import", "add an argument", "replace the expression class", "fix arithmetic inside an f-string". |
| 3 | **Acceptance was declared-tests-only**, so the search learned to game them. | Diff evidence (below): one "repair" patched the *consumer wrapper* with a hardcoded expression, one inverted a branch so `math.ceil` coincidentally matched, one replaced a function body with `return b'\xfb\xff\xef'` — the literal expected output of the visible test. |
| 4 | **Old receipts were quoted as current.** Nov 11–13 numbers (`0/51`, `5/231`, `23.59%`) predate all current code; nothing re-ran them. | Today's gate re-measured everything that *can* be run here, live, and stamped it `2026-12-03T15:43 UTC`. The rest is quarantined as history, never as claims. |
| 5 | **Instant learning was credited without a headroom test.** | Today: teach→held minus cold = **+0.00 pp** — because both arms score 1.00 on the retained families (ceiling effect). The value of crystallize-once/recall-forever is currently *unmeasured*, not proven. |

Speed itself is not the bottleneck and never was: **0.6 s (RT median), 5.3 s (B median), 20.2 s
(H median), $0, 0 model calls, 0 network calls on the repair path.**

---

## 2. Today's live baseline — the three-factor gate, fresh and non-circular

Tool (new, permanent): `canonical/tools/three_factor_frontier_gate_v1.py`
Receipts: `canonical/Immediate_Results/THREE_FACTOR_FRONTIER_GATE_20261203_V1.{json,md}`
(diff root-cause: `..._BLIND_DIFFS_20261203_V1.{json,md}`)

Formula, enforced per task:

```
P_real(pass) = P(x ∈ G)            coverage: solver produced a repair candidate
             × P(found | x ∈ G, T) reachability: stated tests pass in budget
             × P(sound | found)    soundness: HIDDEN audit passes in a fresh
                                   subprocess the solver never saw
```

| Family | n | Coverage | Reach | Hidden-audit survival | P(sound \| found) | P_real | Wilson 95% | median wall |
|---|---|---|---|---|---|---|---|---|
| **H** real upstream bugs (cold) | 4 | 1.00 | 1.00 | 4/4 | 1.00 | **1.00** | [0.51, 1.00] | 20.2 s |
| **RT** teach→held transfer | 3 | 1.00 | 1.00 | 3/3 | 1.00 | **1.00** | [0.44, 1.00] | 0.6 s |
| **RC** cold baseline | 3 | 1.00 | 1.00 | 3/3 | 1.00 | **1.00** | [0.44, 1.00] | 1.7 s |
| **B** authored blind split | 8 | 0.50 | 0.50 | 1/8 | **0.25** | **0.125** | [0.02, 0.47] | 5.3 s |

Instant-learning delta RT−RC: **+0.00 pp** (ceiling effect — see §7 A3 for the honest test).

Precision note (the exact error Phase 11 made, in reverse): the receipt's "soundness" column is
*audit survival over all tasks*; the factor that matters after a found repair is
**P(sound | found) = 1/4 = 0.25 on B** — three of four declared passes were falsified by hidden
audits. Conflating those two numbers is how `7/7 parity` happened. The per-task rows keep them
separate forever.

### Root causes of the blind failures (from captured diffs, not vibes)

| Task | Solver behavior | Pathology | Fix that already exists in this repo (dormant) |
|---|---|---|---|
| B1 clamp | patched `engine/service.py` (the *consumer wrapper*, outside the declared repair target) with `min(max(2*x,0),100) and 5` — hard-coded to the three visible assertions | **out-of-scope repair + test-path gaming** | contract `target_path` scope exists in args but bounded search doesn't enforce it; `behavioral_contract_registry_v2_repair_verifier`, confined-declaration repair docs |
| B2 ceil | inverted `if options is None:` → `if not options is None:` so `math.ceil` coincidentally satisfies both visible asserts | **branch-inversion overfit** | `first_principles_mental_cegis_v1.synthesize_discriminating_predicates` (inputs that separate contract from coincidence) |
| B7 base64 | replaced body with `return b'\xfb\xff\xef'` — the visible test's expected bytes | **output memorization** | input-independence check via discriminating predicates; metamorphic property generation (`metamorphic_habitation_zipper_v1`) |
| B3 nth | real repair, hidden audit passes | — (this is what a pass looks like) | — |
| B4 quantify, B5 grouper, B6 all_equal, B8 bits_hex | `OPEN__NO_VERIFIED_REPAIR_IN_BOUNDED_SEARCH` | **grammar coverage**: needs expression-class replacement, a new import (`zip_longest`), an added argument (`key`), arithmetic inside an f-string | `egraph_and_deductive_synthesizer_v1` + `concept_library_v1.canonicalize_ast_via_egraph` + bottom-up OE (`first_principles_mental_cegis_v1.synthesize_expressions_bottom_up`) |

H/RT/RC passing 10/10 with hidden-audit survival is real and reproduces the earlier 4/4 claim
**live** — those numbers were not stale. But H is in-family (the four design bugs) with n=4:
Wilson lower bound 0.51. It supports *no* parity claim by itself.

---

## 3. The four past mistakes → four automated mechanisms

Each mistake that produced false `7/7`s now has a mechanism that makes it unrepeatable:

1. **Conditional-vs-unconditional math** → the gate never measures `P(pass | x ∈ family)`. Every
   family is run on its own real distribution, with Wilson intervals, and the receipt prints the
   factor decomposition so a conditional number can never masquerade as an unconditional one.
2. **Templates disguised as compilers** → hard rule: a branch keyed on a task name is deleted, not
   added. Coverage must come from grammar (primitives that compose), and the blind B family is the
   standing referee: it is re-authored at fresh sites every phase and never taught.
3. **Circular validation** → the blind split (B) plus hidden audits in fresh subprocesses, plus
   H2 (fresh *real* bugs, §7 A4) which cannot be circular because we did not write the bugs.
4. **Wiring counted as progress** → a capability's score moves only when the gate moves. Registry
   counts (`462`, `2,321`, `98 organs`) are inventory, never evidence — `CAPABILITY_VS_FRONTIER`
   already said it: "462 entries are registered; fewer than a dozen have a number behind them."

---

## 4. What exactly do we need from "the AI model"? (decomposition, then delete the need)

The honest question: a frontier LLM contributes four things we lack. For each, the repo already
contains a zero-weight mechanism — measured today or named with a file path:

| Frontier model provides | What it is, exactly | Zero-weight substitute already in this repo | Residual gap |
|---|---|---|---|
| Open-vocabulary task understanding | arbitrary prose → spec | contract grammar + `TAUGHT_WORD_LEXICON_V1.json` + refusal surface that names the missing word (`DOES_THE_REFUSAL_NAME_THE_MISSING_WORD_20261119_V1.md`) | prose outside the lexicon |
| World knowledge (science, APIs, docs) | retrieval from the open web | `canonical/runtime/jit_knowledge_v1.py` — multi-source, completeness-gated (≥2 independent sources), experience-ranked; github/pypi/npm verified reachable **today** | browser-only sources |
| Search priors (what to edit first) | learned heuristics | `futamura_leapfrog_kernel_v1.localize_fault_ochiai`, `first_principles_mental_cegis_v1.collect_causal_dataflow_graph`, `metamorphic_habitation_zipper_v1.mine_repo_idiom_profile`, `wave53_54 ...unified_fast_learn_repo_history` (mines `.git` into rules) | none measured |
| Candidate ranking / judgment | preference model | test oracles + `synthesize_discriminating_predicates` + e-graph cost-model extraction (egglog-style) | none measured |

**Conclusion (measured, not aspirational):** none of today's three blind gaps (soundness, coverage,
real-OOD measurement) requires a model. `K3 = 0` stays the default. The single honest residual is
open-vocabulary prose grounding; it gets a **measurement-triggered** decision rule (§7 A4): if ≥20%
of H2 real issue texts cannot be mapped into the contract grammar, we revisit a *micro*-model
(millions of parameters, trained only on self-generated prose→contract-DSL pairs) — not a frontier
model, and not before the number says so. "An AI model is a terrible huge thing" is correct, and we
now have the arithmetic to say exactly which slice, if any, is needed.

---

## 5. Frontier state 2026-12-03 (web research) and the steal list

**Coding agents.** SWE-bench Verified is saturated and retired as a differentiator: vals.ai harness
tops at 97.0% (Claude Opus 5), 96.4% (DeepSeek V4 Pro), 96.2% (GPT-5.6 Sol); the maintainers' own
bash-only runs top at 76.8%; SWE-bench Pro (no contamination) tops at 81.2%. Two facts matter more
than the scores: **(a) agent = model + harness — the harness alone is worth ~20 points** (a 20-point
tooling delta dwarfs the 4-point model delta), and **(b) ML.ai's system resolves 86% with retries +
test-driven verification + multi-sample selection vs 58% single-shot** for a leading frontier model.
Also: SWE-Bench Illusion — models name the buggy file from issue text alone 76% on Verified vs 53%
out-of-distribution: much of the leaderboard is memorization, which is precisely why our local
fixtures (unseen by any model) are the honest measurement.
*Steal:* retries-with-verification and candidate selection are harness properties, not model
properties — our bounded search + gate is the same idea at $0; make candidate *selection*
(discriminating predicates) first-class.

**Terminal / computer use.** Terminal-Bench 2.1 tops at ~83–85% (Codex CLI + GPT-5.5 83.4%,
NexAU-AHE 84.7%). Letta Code — **under 200 lines of agent code** with a memory layer — took #1
among open-source agents on Terminal-Bench 2.0 (42.5%), ahead of larger proprietary scaffolds:
small harness + persistent memory beats big scaffolds. OSWorld-Verified is at 85–86.1%
(Qwen3.8-Max), but OSWorld 2.0 (median human time 1.6 h, ~318 tool calls) tops at 20.6% binary /
44.3% partial, and the benchmark authors' failure analysis — cross-source reasoning (42.6%),
visual-spatial precision (41.7%), implicit-state inference and multi-item tracking (39.8%), and
above all **recovery of hidden state** — maps one-to-one onto our version-space / world-model /
MEME dependency-memory organs (36/36 on the dependency-memory scorecard).
*Steal:* the hidden-state failure taxonomy as the design spec for the unified world model.

**Instant / continual learning.** The 2026 frontier moved to structure, not similarity:
In-Place TTT (ICLR 2026 oral — MLP final projection as fast weights, drop-in), TTT-E2E (2.7×
faster than full attention at 128k), ESRL (population-based self-supervision, +31.7% relative),
and Microfitting (cached per-document adapters — *parameter isolation*, +38.2% on enterprise QA).
NVARC won the 2025 ARC Prize with 24% using **synthetic data generation + test-time training on a
4B model** — small model, fast adaptation, not big weights. Note what all four have in common:
**learn-once-store-reuse with isolation**, which is exactly `VerifiedSkillStore.crystallize_code_fix`
+ rung-0 rule stores + JIT knowledge — our mechanism is the symbolic twin of the frontier's
weight-level mechanism, at 0.3 ms recall and $0.
*Steal:* Microfitting's "adapter per document" isolation discipline → one crystallized skill per
(scope, contract), never a global mutable rule soup (the Nov 26 ablation's "contributes nothing"
warning lives here).

**Program synthesis.** Equality saturation is the 2026 compiler workhorse: egglog (Datalog +
e-graphs, Python bindings), Foresight (CC'26: parallel EqSat, ~16× over single-threaded on
matrix-associativity-style workloads), DialEgg (MLIR). For synthesis specifically:
**CE-graphs** (counterexample-guided e-graphs for SyGuS — bottom-up OE enumeration where
counterexamples prune and *guide* growth) and equivalence-reduction methods are the exact
grammar-expansion machinery the B4–B8 misses need.
*Steal:* CE-graph growth ordering — counterexamples (discriminating predicates) steer which
compositions to enumerate first, instead of blind breadth.

**Memory.** Six schools converged (temporal KGs: Graphiti/Zep/HippoRAG 2; OS-tiered: Letta/MemGPT;
self-linking notes: A-MEM; typed multi-agent: MIRIX; SQL/profile: Memori; verbatim+filter:
MemPalace). HippoRAG 2 does multi-hop retrieval in **one** Personalized-PageRank step (10–30×
cheaper than iterative IRCoT). Letta's own result: plain files + semantic search beat specialized
memory libraries on LoCoMo — "is a filesystem all you need?" Our unified model already is that
philosophy compiled (`Weights | 0`, knowledge indexed not embedded, JIT retrieval at query time).
*Steal:* single-step PPR over the capability/lesson graph as the Tier-0 router upgrade.

---

## 6. Elon's five-step loop → the Phase 13 actions

### QUESTION (the only question the system must answer per task)
*Is this task expressible in our grammar (coverage), reachable inside the time budget (search),
and certifiable by a verifier that no hidden check can falsify (soundness)?* Three numbers, one
receipt. Anything that does not move one of the three is a part to delete.

### DELETE (each item has today's evidence behind it)
- **D1 — acceptance by declared tests alone.** B1 patched the test's own import path; B7 memorized
  its expected output. The freedom to "repair anything under `source_root`" is a part. Replace with
  the contract verifier: declared `target_path` scope + discriminating predicates + docstring/mined
  properties. (Organs: `first_principles_mental_cegis_v1`, `metamorphic_habitation_zipper_v1`,
  contract-scope machinery already in args.)
- **D2 — every task-name-keyed branch** in search/synthesis (`if "csv" in low` archetype). Rule:
  branches keyed on task identity are deleted; only grammar expansions survive. A branch that
  solves one named task is `O(K)` debt; a primitive is `O(B^d)` asset.
- **D3 — wiring counts as evidence.** Registry counts never move a score; only gate movements do.
- **D4 — stale receipts as current claims.** Nov 11–13 JSONs are history. Every claim carries a
  2026-12-03-stamped live receipt or it is not made.
- **D5 — duplicate doors.** One door (`brain_unified_model_v1.solve`), one router, one executor
  chain (the Nov 26 leapfrog plan §3.2: 593 routed ids vs 1,563 unreachable executable surfaces).
  Delete walls, not engines; no new adapters.

### SIMPLIFY (one core — the parts already exist, dormant)
One runtime = e-graph/equality-saturation core + typed bottom-up OE synthesis with CE-graph
counterexample growth + version space + planner + JIT knowledge + crystallizer, exposed through the
existing capability bus (`wave53_54_unified_capability_bus_and_leapfrog_v1`: `unified_fast_spine()`,
`unified_fast_learn_repo_history()`, `unified_fast_repair_repo()`). The five dormant mega-engines
map onto the core without rewriting any of them:

| Dormant engine (lines) | Core role | Entry points |
|---|---|---|
| `egraph_and_deductive_synthesizer_v1` (3,452) | equality-saturation optimization/memoization/parallelization | `egraph_optimize_function`, `memoize_function`, `add_thread_pool_parallel` |
| `first_principles_mental_cegis_v1` (4,241) | Cegis loop + bottom-up expression synthesis | `synthesize_discriminating_predicates`, `synthesize_expressions_bottom_up`, `collect_causal_dataflow_graph`, `egraph_canonicalize` |
| `metamorphic_habitation_zipper_v1` (3,846) | metamorphic property generation + multi-signal localization | `mine_repo_idiom_profile`, `localize_fault_multisignal`, `parse_pytest_failures` |
| `concept_library_v1` (2,720) | AST evaluation + e-graph canonicalization | `canonicalize_ast_via_egraph`, `eval_pure_ast_expr`, `executable_ast_bytes` |
| `futamura_leapfrog_kernel_v1` (3,744) | Ochiai localization + AST splicing + rung-0 rule store | `localize_fault_ochiai`, `splice_ast_byte_span`, `load_rung0_rules` |

### ACCELERATE (insanely fast — the budget is the spec)
- Tier 0 recall **< 1 ms** (skill store; Angluin L* active learner < 1 ms in `hidden_arsenal_unifier_v1`).
- Tier 1 composition **< 10 ms** (OE-SyGuS; today's RT median is already 0.6 s end-to-end).
- Tier 2 bounded search **≤ 30 s** (today's worst live task: 25.0 s, H/ichunked_zero).
- Frontier comparison per task: 3–14 min, $0.08–$32, median $3.26. We are already 10–40× faster
  at $0 on every family measured today; the speed work that remains is only what A2's enumeration
  demands (then: Foresight-style parallel EqSat, zygote worker pool — both already in repo).

### AUTOMATE
- `three_factor_frontier_gate_v1.py` runs: full at every phase boundary; `--self-check` + B-family
  as a fast pre-merge probe. Receipts are mandatory; no receipt, no claim.
- **Blind-site rotation:** every phase authors fresh B sites (today: 8, all
  build-time-validated — pristine passes both suites, fault fails visible) and never teaches them.
- Wilson intervals are printed, never hidden; crashes count in the denominator.
- **State isolation:** the first gate run bumped a shared concept-library usage counter
  (468→470, reverted) — solver runs mutate tree state through crystallization paths. Gate runs
  must point all state at isolated paths (the `BRAIN_JIT_KNOWLEDGE_STATE` env pattern already
  exists); until then, every gate run ends with a `git status` check and any incidental state
  bump is reverted and reported, never silently kept.

---

## 7. Pre-action math (Iteration 5) — the gate on the plan itself

This section exists because Iteration 4 claimed `7/7 parity` with broken math. Rules here:
(a) every planned action carries expected deltas with pessimistic/expected/optimistic bands;
(b) every assumption has a cheap experiment that measures it **before** wiring;
(c) a family that lands below its floor is a declared FAILURE that blocks the next action.

### 7.1 The parity target and the arithmetic of proving it

Parity is claimed on the **H class** (real upstream Python bug, upstream tests = SWE-bench
Verified class). Reference band read 2026-12-03: floor **0.768** (maintainer-run bash-only),
saturated-harness top **0.97**, OOD localization reality check **0.53** (SWE-Bench Illusion).

Proof tiers (Wilson 95%, computed):
- n=12, 12/12 → lower bound 0.757 — **not** parity.
- **n=15, 15/15 → lower bound 0.796 ≥ 0.768 — parity proven.**
- **n=25, ≥24/25 → lower bound 0.804 — parity proven.**
- n=20, 19/20 → lower bound 0.764 — "equal within noise", not proven.

So the parity oracle must be an H2 family of **≥15 fresh real bugs** (§7 A4). Today H is 4/4 with
lower bound 0.51 — it licenses no claim, and the plan says so out loud.

### 7.2 Planned actions, measured deltas, and the experiments that precede them

**A1 — Soundness core (D1 enforcement + discriminating-predicate acceptance).**
Replay today's three falsified diffs as the test: a candidate is rejected if (i) it touches a file
outside the declared contract target, (ii) its behavior is input-independent or its diff contains
literals equal to observed expected outputs, or (iii) discriminating predicates synthesized from the
docstring contract (e.g., "smallest option ≥ x" probed at x inside/outside the option list) fail.
- *Pre-action experiment (minutes, before any wiring):* re-run B1/B2/B7 with scope enforcement +
  constant-literal rejection only. Math: rejection alone converts P(sound|found) 0.25 → 1.0 by
  construction (the three falsified passes become rejections); pessimistic P_real(B) stays 0.125
  (B3 still passes; the three become OPEN), expected 0.375 (B1/B2 are single-expression in-scope
  restorations the bounded search can find once gaming is barred), optimistic 0.50 (+B7).
- *Floor:* if the experiment cannot reject all three diffs, A1 is redesign-before-code.

**A2 — Grammar core (D2 + dormant OE/e-graph engines for coverage).**
Import-aware bottom-up OE synthesis with CE-graph counterexample growth targeting exactly the four
miss classes: expression-class replacement (B4), import introduction (B5), argument addition (B6),
arithmetic-in-f-string (B8).
- *Pre-action experiment:* enumerate the B5 fix (`zip_longest` import + `fillvalue` arg) with the
  dormant `synthesize_expressions_bottom_up` over the pinned file's own AST; if the combinator
  grammar cannot express it in < 10 s, the grammar (not the search) is the blocker and A2 grows the
  primitive set (one primitive per miss class, each expanding a complexity class, never a task
  branch).
- *Delta math:* coverage(B) 0.50 → pessimistic 0.50, expected 0.75 (B5/B6 are core OE territory),
  optimistic 1.00. Combined with A1: P_real(B) pessimistic 0.125, expected ~0.56–0.63, optimistic
  ~0.75.
- *Floor:* after A1+A2, P_real(B) < 0.375 ⇒ declared FAILURE ⇒ redesign the search core (not more
  primitives) before any parity discussion.

**A3 — Instant-learning value test (the honest breakthrough measurement).**
Today's RT−RC = +0.00 pp is a ceiling artifact: both arms solve everything, so learning cannot show
value. The headroom test: seed `VerifiedSkillStore` with the verified repairs from H/RT (boundary,
zero-consumption, encoding classes), then re-run the **B family cold** and measure Δcoverage.
- *Math:* if crystallized rules transfer, B4–B8 (same fault classes at new sites) should see
  coverage rise; expected Δcov(B) ∈ [0, +0.25]; if Δ = 0 again on a distribution with headroom, the
  crystallizer→search recall path is broken and becomes the first wiring target (this is the
  Nov-26 ablation's "contributes nothing" finding, re-measured on a fair distribution).
- *Floor:* Δcov(B) = 0 after wiring ⇒ instant learning is not yet a capability; claims about it
  are withdrawn until measured. The user's hypothesis ("instant learning solves everything") is
  tested here, not asserted — and today's data says the mechanism exists (0.3 ms recall, 55.3 ms
  learn-per-experience, Nov 26 receipt) but its *contribution to repair* is unproven.

**A4 — H2: manufacture the parity oracle from real GitHub history (no Docker needed).**
github.com is reachable from this sandbox (verified today: boltons HEAD `d31d821d`, more-itertools
HEAD `4d6bc06f`). Mine pinned upstream repos for real fix commits with upstream tests (the same
pattern as the four H fixtures, which reproduce 4/4 live), build ≥15 tasks at commits **after**
those, hidden-audit each with tests the solver never sees, and run the gate.
- *Math:* H2 P_real ≥ 0.768 point estimate at n≥15 ⇒ parity language unlocked (tier table §7.1);
  0.50–0.768 ⇒ "trajectory, not parity"; < 0.50 ⇒ FAILURE ⇒ neighbor-test regression guard and
  multi-file handling jump the queue (the Nov 24 finding: 72% of candidates break a neighboring
  test on big repos).
- *Assumption flagged:* H1's 4/4 does **not** extrapolate — real issue-text tasks add localization
  load (Illusion: 53% OOD). Our search localizes by tests+mutation without issue text, which may
  beat or lose to that; only H2 knows.

**Ordering by leverage-per-minute:** A1 experiment → A1 wiring → A3 experiment → A2 experiment →
A2 wiring → A4 (H2 is the longest pole; start mining in parallel). Re-run the full gate after
every step. The plan iterates (Iteration 5 → 6 → …) until either the math shows ≥ floor or a
FAILURE declaration forces a redesign — never until the numbers look nice.

### 7.3 What the math says about "equal to or ahead of today's frontier"

Honest answer, before any of A1–A4 lands: **we are not yet measurably at frontier parity on an
unseen distribution** (B = 0.125, H2 does not exist). We *are* ahead of frontier on every axis we
can measure today: speed (0.6–25 s vs 3–14 min), cost ($0 vs $0.08–$32), model dependence (0 calls
vs every frontier system), and verification honesty (hidden-audit survival printed per task; the
frontier boards' own maintainers note weak tests and handed-to solutions in ~⅓ of SWE-Bench+
passing patches). The plan's job is to convert the two measured deficits — soundness 0.25 and
blind coverage 0.50 — into passes using only parts that already exist, then let H2 arbitrate
parity. If the math below the floor fails after A1+A2, the FAILURE rule fires and the search core
gets redesigned before a single parity word is written.

---

## 8. What we will NOT do

- Not design against any benchmark. Benchmarks measure; the gate measures us; H2 will be
  manufactured from real history nobody authored for us.
- Not add a task-name branch, ever. D2 is a hard rule with the blind split as referee.
- Not count wired organs, registry entries, or engine numbers as capability.
- Not quote a receipt older than the code that produced the claim.
- Not call a model until A4's prose-mapping number forces the question, and then only a micro-model
  trained on self-generated prose→DSL pairs.

## 9. Honest limits of this document

- n is small everywhere: H/RT/RC n=3–4, B n=8. Wilson intervals are in the receipts; the parity
  tiers in §7.1 exist precisely because small-n point estimates prove nothing.
- The sandbox has no Docker/Chromium, so OSWorld/MiniWoB/Terminal-Bench **cannot** be re-run here;
  their frontier numbers are quoted from published boards (Dec 2026 reads) and labeled as such.
- B faults are authored by us (validated pristine-pass/fault-fail, but authored). They are
  anti-circular by construction (never taught, hidden audits, fresh sites per phase) but they are
  not real bugs — H2 is the real-bug oracle, which is why no parity claim exists without it.
- Producer-run numbers are not independent verification (AGENTS.md rule 4). The gate's audit half
  is a separate process and separate test files, but the same hand authored both sides; H2's
  upstream tests are the first verifier we did not write.

## 10. Artifacts produced this turn

| File | What it is |
|---|---|
| `canonical/tools/three_factor_frontier_gate_v1.py` | the automated non-circular gate (self-check + 4 families + receipts) |
| `canonical/Immediate_Results/THREE_FACTOR_FRONTIER_GATE_20261203_V1.{json,md}` | fresh live baseline (18 tasks) |
| `canonical/Immediate_Results/THREE_FACTOR_FRONTIER_GATE_BLIND_DIFFS_20261203_V1.{json,md}` | patch-level root-cause evidence for the 3 falsified passes |
| `PHASE13_ZERO_MODEL_PARITY_PLAN_20261203_V1.md` | this document |

## 11. References (read 2026-12-03)

- SWE-bench Verified boards: vals.ai/benchmarks/swebench (Sep 2026 read; 97.0/96.4/96.2%);
  swebench.com data via personalagentbench.com (Nov 2026 read; bash-only top 76.8%, full-board top
  79.2%, SWE-Bench+ weak-test note); benchlm.ai (Dec 2 2026; Opus 5 96%); ml.ai blog (SWE-bench Pro
  81.2% top; ML.ai 86% vs 58% single-shot; SWE-Bench Illusion 76%/53%).
- Terminal-Bench: tbench.ai v2.1 (Codex CLI + GPT-5.5 83.4%; NexAU-AHE 84.7%); systems-analysis.info
  Terminal-Bench survey; Letta Code Terminal-Bench 2.0 #1-OSS at <200 lines (agentmarketcap.ai,
  Apr 2026); entropi.ai memory survey 2026 (six schools; HippoRAG 2 one-step PPR; Letta filesystem
  result).
- OSWorld: benchlm.ai/llm-stats/x-apps reads (OSWorld-Verified top 86.1% Qwen3.8-Max; OSWorld 2.0
  20.6% binary → 44.33% partial v2.1; failure taxonomy: hidden-state recovery, cross-source
  reasoning 42.6%, multi-item tracking 39.8%).
- ARC: arcprize.org/results (ARC-AGI-2 top 95.8% GPT-6.2 Astra; ARC-AGI-3 launch <1% frontier →
  81.2% Fable 5.2 via harness; NVARC 2025 = synthetic data + TTT on 4B; StochasticGoose 12.58%
  preview).
- Continual/instant learning: arXiv 2604.06169 (In-Place TTT, ICLR 2026 oral); VentureBeat TTT-E2E
  (Jan 2026); arXiv 2610.24137 (ESRL); arXiv 2611.20258 (Microfitting).
- Synthesis: blog.sigplan.org "Equality Saturation: An Incomplete Project" (Oct 2026; egglog
  guidance); Foresight, CC'26 (parallel EqSat ~16×); CE-graphs for SyGuS (ceur-ws Vol-4008);
  "Program Synthesis with Equivalence Reduction" (NSF par).
- Repo-internal doctrine reused: `FRONTIER_LEAPFROG_PLAN_20261126_V1.md` (reachability is the
  bottleneck; one router, one executor chain), `CAPABILITY_VS_FRONTIER_20261126.md` (measured tier
  discipline; skill-store ablation "contributes nothing"; 55.3 ms learn / 0.3 ms recall),
  `COVERAGE_IS_THE_BOTTLENECK_20261119_V1.md`, `AGREEMENT_IS_NOT_EQUIVALENCE_20261119_V1.md`,
  `AGENTS.md` (receipt caps, no self-promotion, honest baseline rules).
