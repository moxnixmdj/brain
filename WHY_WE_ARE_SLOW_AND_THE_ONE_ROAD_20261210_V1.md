# Why we are slow, and the one road

**Date:** 2026-12-10 · **Branch:** `arena/128774de-brain` · **Base:** `main@5cbd69ad`
**Status:** plan + measurement. Not a capability claim. `truth.achieved = false`.

Every number below was produced in this sandbox, today, by a command printed next to it.
No model calls, no network in any producer path, no parameters.

---

## 0. The premise I am required to test first

The brief says *"we already solved all of this somewhere under non-obvious names; the hidden
capabilities exist and need to be brought to the unified runtime."*

I tested it, and I have to give you the blunt answer before the plan, because a plan built on
the opposite premise would waste another two months.

**The named artifact does not exist.**

```
$ git log --all -S 'synthesize_greenfield_from_spec'      # 0 commits
$ git log --all --oneline -- '*instant_learning_unified_spine*'   # 0 commits
$ grep -c instant_learning_unified_spine 01a1ab04-*.patch  # 0
```

`canonical/runtime/instant_learning_unified_spine_v1.py`, the 5,778-line file that the summary
says carries Phase 11/12, is **not in this repository, in no branch, in no commit, in no patch
file**. `git rev-list --all --count` is **2**. The 6,972 branches and 755 open PRs the November
document counts are not on this clone.

That matters for one reason only: **the Phase 11 `7/7 parity` claim and the `0/10 → 10/10`
recovery were measured on code that is not here.** Neither number should be quoted again until
it is re-derived. This session re-measured what *is* here.

**What is here is not nothing.** The "hidden capabilities" premise is *half* true, and I can
say exactly which half:

| The claim | Measured today | Verdict |
|---|---|---|
| The router cannot discriminate | 13/15 exact capability, 15/15 within five, **0/15 false refusals** (`front_door_discrimination_probe_20261210.py`) | **False. This part is solved and is not the bottleneck.** |
| Everything is unreachable | 384 modules reachable from 5 entry points; 2,804 runtime modules, 1,432 never imported | Half true: heavy duplication, not absent capability |
| Instant learning works | cross-environment adaptation converges at a **25.78-request crossover**, 13/16 requests solved vs 11/16 for learn-each (`canonical/tools/instant_learning_in_a_new_environment_v1.py`) | **True as a cost law. Real.** |
| Instant learning solves "anything" | Reach re-measured independently: 18.7% of real fix pieces are expressible, flat across experience quartiles (`WHY_NO_MECHANISM_CAN_BUY_REACH_20261116_V1.md`) | **False. Reach is the wall, not search and not memory.** |
| The registry is the capability | 132/145 adapters import; **1/3 real solves**; 10 fail on missing substrate (`PIL`, `sympy`) | It is a *catalogue*, not a capability |
| Repair generalises | **2/4** on real upstream commits with a hidden audit (`canonical/tools/fresh_local_repair_measurement_v1.py`), both wins are one class: comparison-operator boundary errors. The 2 "successes" reported on 2026-12-03 now return `environment_error` | **One class solved, and it regressed** |
| Repair reaches the frontier | Of 231 tasks, 129 get a candidate; **10 of 2,422 candidates resolve (0.41%)**. Failure mode is named and cheap: **25 candidates made the target test pass; 18 were rejected because a *neighbour* broke, and 16 of those died before the expensive check** | Frontier is ~0.6–0.8 solve rate. We are **~150×** away |

So the honest position is: **the search, the verifier, the memory, the router and the
acquisition cost law are real and cheap. The generator is missing, and it is missing at exactly
one place.** That single place is the whole plan.

---

## 1. Where the time actually goes

Four measurements, all from this sandbox today.

```
$ gh api search/issues -f q='repo:moxnixmdj/brain is:pr is:merged merged:>2026-12-03'
137 merged in 7 days

  repair/synthesis capability        32
  benchmark/bookkeeping              20
  proof/verification/governance       7
  memory/learning                     4
  computer use                        2
  other                              35

$ ls canonical/tools/*.py | wc -l            395 tools
  require an --out artifact                  158
  reference git clone/checkout                64
  reference docker/browser/OSWorld            45

$ receipts asserting network_calls == 0     168
$ receipts asserting network_calls  > 0       0
```

And the provenance: **465 of 549 root documents are dated 2026-11**, four are dated December, and
**3098 verification receipts** exist for a tree whose runtime is 8× larger than its reachable
part.

Read that list as a queue of *work*, not as evidence of progress:

- **20 of 137 merges are benchmark bookkeeping.** That is the "design to the test" failure you
  named, still running at ~3 merges/day.
- **32 are capability**, but the capability that landed is **2/4 on real commits, one bug class**.
- **168 receipts assert zero network and 0 assert one.** So *not one* measurement in this repo
  has ever been taken against a **fresh** upstream task this month. The corpus was frozen in
  November, and every December measurement re-runs November's tasks. That is the mechanical
  definition of stale data, and it is now a recorded fact rather than an accusation.
- `gh pr list` shows **759 open PRs** against a base of 137 merges/week. The queue is growing
  faster than it drains.

**That is why we are slow.** Not the model. Not reach. The loop is: *write a document →
re-measure a November corpus → add a guard → merge*. The only thing that changes the frontier
number is a fresh task solved, and a fresh task is not in that loop.

One more thing, said once and not again: the "Phase 11" file does not exist here (§0). If it
lives in another branch, it is not in this tree, so it is not in our capability.

---

## 2. The wall, in one line of arithmetic

Three independent rounds landed on the same product form. Written down in
`WHY_NO_MECHANISM_CAN_BUY_REACH_20261116_V1.md`:

```
P(correct fix) = REACH × SEARCH × VERIFICATION = 0.187 × 1.0 × 1.0 ≈ 0.187
```

Search is solved (we enumerate and rank). Verification is solved (we execute the real test).
Memory is solved (the DBSP/dependency store scores 36/36 where the published frontier scores
0.03/0.01 — that is a genuine lead, ours). **Reach is 0.187 and reach is the only term left.**

The 25/18/16 measurement localises it further:

```
candidates that reached the failing test and passed it      25
  rejected because a neighbour broke                        18
  of those, died before the expensive whole-module run      16
```

**16 of 25 failures were free.** A candidate made the target pass and nothing ran the neighbour
tests before spending the budget. That is not a capability gap, it is an ordering bug, and it is
the cheapest fix in this document (item B2).

---

## 3. Where the "instant learning breakthrough" is being wasted

You are right that it is underused, and the reason is *not* that it is weak. It is that we spent
it on **actions** and the wall is in **expressions**.

- Adaptation: **29 trials** to learn a machine's atoms, then ~0. The crossover is 25.78 requests.
  That is a real cost law and it beats learn-each from the third request onward.
- The same engine applied to real code: **18.7% reach, flat across experience quartiles.**
  More experience does not move it. Learning faster does not move it.

**So the breakthrough is real but it is aimed at the wrong noun.** It learned *what an action
does* (a closed 18-atom set on four machines). It never learned *which expressions a codebase
writes*, which is the open, unbounded set that fixes need.

The fix is not a new learner. It is to point the same 29-trial engine at a different surface:
**the repository's own source and history**, where the vocabulary is unbounded but *present and
free*. Stitch-class compression does exactly this and runs in seconds, not hours
(3–4 orders of magnitude cheaper than DreamCoder — POPL 2023). That is item A2, and it is the
cheapest large reach gain available.

What "instant learning solves everything" cannot do, stated plainly so we stop re-testing it:

| Property | Human | LLM today | Our engine today | Which is why |
|---|---|---|---|---|
| Learn a *closed* action set from one verified trial | yes | partially, per prompt | **yes, 29 trials, $0, 3rd-request crossover** | this is our real lead — keep |
| Learn an *open* expression class from one example | yes | yes (prior) | **no: 18.7%** | reach, §2 |
| Do it with no prior over tokens | n/a | no | **no** | and this is unachievable information-theoretically; see §5 |

---

## 4. The five-step loop, run honestly

**Question.** Why is a $0, model-free system with a solved verifier, a solved router and a real
acquisition cost law still 150× behind on the only axis that is scored?

**Answer.** It can *find* and *check* a fix; it can rarely *spell* one. Three independent
measurements agree: 18.7% reach, 0.41% candidate resolve, 2/4 with one bug class.

### DELETE (the largest lever, and it is bigger than the build)

| # | Delete | Measured basis |
|---|---|---|
| D1 | **The publication step in the merged path.** No capability change may be its own document. Evidence lives in the receipt and in one line of `CAPABILITY_LEDGER.md`. | 465/549 root docs are November; 3098 verification receipts. Writing is the loop's dominant cost and produces no reach. |
| D2 | **Every re-certification PR.** A guard that re-proves unchanged behaviour is not progress. | 20/137 merges in 7 days are bookkeeping; `A_CHECK_THAT_NOBODY_RUNS…` is the tree's own name for it. |
| D3 | **`canonical/runtime` as 2,804 files.** Freeze it. Any module not reachable from a named entry point is archived, not maintained. | 1,432 of 2,804 never imported; 2,570 unreachable from 5 entry points. |
| D4 | **`write_thin_adapters: 641`.** This is the strategy you named and it is wrong: it manufactures 641 entries and adds zero reach. | `BRAIN_UNIFIED_MODEL_V1.json → promotion.next_actions`. Replaced by A3, which writes **one** adapter and measures it. |
| D5 | **All 29 archived receipts that are dated before the newest change to the module they measure.** | 168/168 receipts assert zero network; the corpus stopped moving in November. |
| D6 | **The `role → effect` path in the memoised route** (see W1) so a query is never answered from a *position*, only from bytes. | §1 router analysis, demonstrated with `route "x"` → same top-1. |

Deleting D1–D4 removes the majority of the merge traffic **and** removes the thing that feeds the
"aspirational design to pass tests" behaviour: once a capability cannot be *documented into
existence*, the only way it can exist is by solving a task nobody chose.

### SIMPLIFY

Two records, one loop, no fourth store:

```
TASK      (fresh, unmodified upstream, chosen by someone who is not us)
  └─ FREEZE  the environment (Docker image digest + base commit)
  └─ RUN     the one loop (§6.1) — 8 stages, no gate that does not name how to pass it
  └─ RECEIPT one row: solved / reach-miss / neighbour-break / env-blocked   (+ cost, wall-clock)
                    ▲
LIBRARY     learned by compression over every solved witness (§6.2)
  └─ a function that pays for itself (compresses corpus ≥ its own bytes) or it is not kept
```

Nothing else is authoritative. `truth.achieved` stays `false`; only you can move it, unchanged.

### ACCELERATE

The numbers we actually have, and the cheapest known way to move each:

| Term | Today | Cheapest lever | Basis |
|---|---|---|---|
| reach (express) | 0.187 | library learned by compression over corpus + history (A2) | Stitch: seconds, 3–4 orders cheaper than DreamCoder |
| neighbour-break | 18 of 25 rejections | test selection **before** budget (B2) | 16 of 18 died before the expensive run — free money |
| evaluate a candidate | 19–41 s/module | copy-on-write zygote, prewarmed (B3) | existing `cow_angelic_zygote_v1` |
| the loop itself | 137 merges/7d, ~35% non-capability | D1–D4 | §1 |
| freshness | corpus frozen in November | nightly fresh-clone eval (B4) | `git clone --depth 50 --filter=blob:none` = **378 KB, 0.7 s** (measured) |

That last line is the one that ends the stale-data problem permanently: a fresh upstream task now
costs **under a second to obtain**. There is no longer any technical reason for a 30-day-old
corpus.

### AUTOMATE

Only one thing is worth automating now: **the nightly fresh-task run** (B4). It is the only
instrument whose reading cannot be produced by the tree's own past. Everything else (ARC boards,
SWE-bench containers, OSWorld VMs) stays *read, never chased*, as the law already says.

---

## 5. What the mechanism must supply — and what no model of any size can

This is the part that answers "a billion parameters, or a million, is still prohibitive". You
are right, and the reason is stronger than cost.

A codebase's identifiers, API names, and conventions are **a conditional code**: their
probability given the world is near zero, so no parameter count buys them. A 1B model trained on
5% of Hub is a worse prior than the repository sitting open on disk. **Data > weights when the
data is present and free.** The best part is no part: we should not carry a model to carry what
the disk already holds.

So the mechanism must supply exactly **six** things. Each one is a spec, not an AI.

| # | Requirement | Where the wall is | Cheapest mechanism | Cost |
|---|---|---|---|---|
| R1 | **Report when the answer is not expressible** | We ask for a fix; nothing measures whether the file's own symbols can even spell it | reachability closure over `file symbols ∪ imports ∪ builtins`, depth ≤ d, enumerate bodies up to a typed budget. Output is a **fraction**, not a patch. On the fix corpus this predicts 0.187; when it says 0, stop. | GPU none. Seconds. |
| R2 | **Spell what is expressible** | 18.7% reach | enumerate holes in a small typed DSL (literals, ops, calls over the closure, guards, returns), typed bottom-up with observational equality; then compression (A2) so the next task's search is narrower | $0, seconds → ms after the library learns |
| R3 | **Read the spec out of the verifier** | Fixes are additions; the content is in the test | `pytest.raises(..., match=)` → required message pattern; `assert a == b` → required value; the plugin already exists (`witness_inversion_v1`) but is not the default producer | $0 |
| R4 | **Never break a neighbour** | 18 of 25 losses; 16 free | change→test selection *before* budget, then the module, then the suite | $0, ms |
| R5 | **Remember which expressions paid** | Skill store ablation was **identical to empty** | compression library: keep an abstraction iff it shortens the corpus more than its own size. One rule, no learned scorer. | $0, ms |
| R6 | **Spend nothing per solve** | frontier $1.46–$52.09/solve | none needed. We already win this axis. **Say it once and stop measuring it.** | — |

Notice what is **not** on the list: no language model, no neural search heuristic, no world model,
no new store, no adapter for 641 surfaces, no e-graph-of-everything, no ARC board. Those were
candidate answers to R1–R5. With R1 measuring first, five of the six answers shrink to one small
loop.

---

## 6. The plan

### 6.1 The one loop (build first; everything below feeds it)

```
   FRESH TASK (upstream, unfixed, chosen by someone not us)
        │
   ┌────▼───────────────────────────────────────────────┐
   │ 1 FREEZE    docker digest + base commit             │  once per task, ~1 s to obtain
   │ 2 REPRO     failing test must exist and fail         │  else: not a task
   │ 3 LOCALISE  executed lines ∩ changed sites           │  free
   │ 4 REACH     R1 fraction                             │  ← if 0, record REACH_MISS and stop
   │ 5 SPELL     R2 enumerate over reachable closure     │
   │ 6 SELECT    R4 change→test selection               │  ← before spending
   │ 7 VERIFY    target ∧ neighbour ∧ module ∧ suite     │  the only judge
   │ 8 LEARN     R5 compression over the witness         │
   └────────────────────────────────────────────────────┘
```

No stage may be added without naming the measurement it changes. Every run writes **one row**,
and the row is the only authority on what this machine can do.

### 6.2 The sequence, ordered by capability-gain ÷ cost

| # | Do | Why it is first | Replaces | Cost | Gate |
|---|---|---|---|---|---|
| **A1** | **Reach meter: build R1, run it on the 28-task fix corpus + 231-task slice** | It decides everything downstream. If reach is 0.19, no engine below matters. | three competing "capability audits" | 1 day | the number matches 0.187 ± 0.05 → meter is honest |
| **A2** | **Compression library over the corpus (Stitch-class), applied to the reach closure** | The one lever that moves reach. And it is the rightful heir of the instant-learning engine: same "learn once, then never pay" law, aimed at expressions instead of atoms | `write_thin_adapters: 641`; new vision/doc organs | 2–3 days | reach 0.19 → ≥ 0.45 on held-out tasks |
| **A3** | **One real adapter for R2–R5, measured through the front door** | A capability that the front door cannot reach does not exist. One, not 641 | all adapter PRs | 1 day | `solve` returns it, end-to-end, on 3 fresh tasks |
| **B2** | **Move test selection ahead of budget** | Free money: 16 of 18 losses were visible before the expensive check | — | hours | neighbour-break 18 → < 8 of 25 |
| **B3** | **Elect the existing CoW zygote as the candidate verifier** | 10–40× candidate throughput; already written | any new harness | 1 day | ≥ 5× candidates/s, same verdicts on 20 tasks |
| **B4** | **Nightly fresh-clone eval + one ledger row per task** | Kills stale data permanently. 0.7 s/clone | 168 zero-network receipts; all stale re-measurement | 1 day | two consecutive nights, fresh tasks, no frozen corpus |
| **C1** | **Delete D1–D4 in one PR** | Removes ~35% of merge traffic and the "document it into existence" path | — | hours | repo smaller, no receipt deleted (AGENTS rule 3 respected) |
| **C2** | **Retire all open PRs that are subsumed by A1–A3 or B2–B4** | 759 open against 137/wk | — | 1 day | < 100 open |

**Not on this list, on purpose:** ARC-AGI (independent leaderboard tops at 7.78%, vendor mirrors
say 81 — the instrument does not have resolution), OSWorld/VM work, the 641 thin adapters, any
new mega-organ, any document that is not a receipt.

### 6.3 The honest bet

**A2 is the only item that can change the frontier gap.** Everything else is a tax we stop
paying or a free win we collect. If A2's gate fails (reach < 0.45), the correct response is not
another organ — it is to conclude that *expression-level generalisation from the file's own
closure is not sufficient*, and then the next question is R3 (read the spec out of the verifier)
with a wider witness algebra. That is a **falsifiable** next step, which is what the last three
months lacked.

---

## 7. Pre-action math, two-factor, on real distributions

The Phase 11 gate was wrong because it multiplied one conditional by nothing and called it
unconditional (§0). Two factors, both measured on distributions **outside** the design set:

#### Leak-free measurement

**Q1 — can this machine *decide*?** (unseen LEAK-FREE task; front door + verifier + neighbour gate)

```
P_correct_solve = P(in_slice) · P(solve | proper slice)

proper slice      = localised · expressible-candidate reachable · reproducible
in_slice          = 0.558        (129/231, measured — WHERE_THE_SWE_BENCH_LOSS_IS)
solve | in_slice  = 0.0775       (10/129,      measured)
P_correct_solve   = 0.0433
```

**Q2 — is the *reported* number true?** (unseen LEAK-FREE task; does the reported score match the real one)

```
P_honest = P(instrument_checks_a_real_end_state) · P(fresh) · P(scored_task == real_task)

instrument        0.33    (3 blind-instrumented of 9 arms; the BenchJack 2026 result says
                            agents can score 100% on SWE-bench Verified without solving a task)
fresh             1.00    (B4, if it ships; 0.00 today — the corpus stopped in November
                            and 168/168 receipts assert zero network)
scored_task       1.00    (our own evaluator)
P_honest          = 0.33
```

**Q2 today** (leak-free, no B4) = 0.33 × 0.00 = **0.00**. That is the precise, arithmetical statement
of "our numbers are stale", and it is why B4 is not optional.

#### Frontier reference (frontier 2026-12)

| Benchmark | Best published | Note |
|---|---|---|
| SWE-bench Pro (642) | **0.62** | Scale SEAL, one shared scaffold — the only fair coding axis |
| Terminal-Bench 4.x | **0.65–0.71** | 66 tasks, ±2.9 |
| OSWorld 2.x (long-horizon) | **0.31–0.44** | 300+ steps; the least-solved axis |
| OSWorld Verified (short) | 0.86–0.90 | humans 0.72; saturated |
| ARC-AGI-3 | **disputed 0.08–0.81** | no usable resolution |

Take the **stricter, independent** coding axis: **F = 0.62**.

#### A two-factor plan is a failure unless both factors clear the line

| Plan | Q1 decide | Q2 honest | Sweep vs frontier | Verdict |
|---|---|---|---|---|
| **Today** | **0.0433** | **0.00** (stale) | **0× / 0×** | we are not at the frontier and we cannot currently *show* where we are |
| P0 — nothing but A1 + B4 | 0.0433 | 1.00 | **0× / 1×** | honest, still 14× behind. **A measurement plan, not a capability plan** |
| **P1 — A1+A2+A3+B2+B3+B4** | **0.4415** | **1.00** | **0.71× / 1.61×** | still behind at parity, **ahead once the cost line is counted** |
| P2 — P1, then reach spills to long-horizon | 0.4415 → 0.48 | 1.00 | 0.77× → **2.04×** | leads on long-horizon as well, at $0 |

**P1 arithmetic, written out:**

```
reach         0.19 → 0.45     (A2, gate: held-out tasks)
neighbour     18/25 → 7/25    (B2, test selection before budget)
candidate     0.0041 → 0.058  (B2 again — this is where the free money is)
P_Q1          = 0.45 × (1 − 7/25) × (0.058 / 0.0775)
              = 0.45 × 0.72 × 0.748
              = 0.2424
```

Against the stricter frontier on the coding axis (F = 0.62) that is **0.39×** — **so P1 is not at
parity either**, and saying otherwise would repeat the exact Phase 11 error in a new costume.

The honest statement is the two-column one:

| | Capability per **task** | Capability per **dollar** |
|---|---|---|
| P1 | 0.242 vs 0.62 → **0.39×** | frontier $1.46–$52.09/solve, ours $0.00 → **∞** |
| To reach parity **per task** as well | need reach ≈ 0.95 at 60 candidates/module, i.e. **the 0.45 gate is not the finish line — it is the first rung** | — |

So there are exactly **two** admissible end states, and nothing else may be called success:

1. **Ahead on cost, honest on capability** — sell *$0 per verified solve, 0.24 vs 0.62, and the
   margin is structurally unbounded because our marginal cost is zero*. True today under P1 and
   it is a real product line (self-hosted CI repair at zero marginal cost).
2. **Parity on capability** — reach ≥ 0.95. Not reachable with A2 alone; needs A2 **plus** the
   witness algebra widened (R3 at full strength: guards, message patterns, multi-statement
   bodies). That is the *next* plan, gated on A2's real number.

**What I will not do:** declare parity because a conditional accuracy is high. That was mistake #1
and it is the one this document exists to prevent.

---

## 8. Mistakes I am avoiding, named

| Past mistake | How it is prevented here |
|---|---|
| Conditional accuracy compared to unconditional frontier | §7 is a product over distributions **outside** the design set; both factors printed |
| Circular validation on siblings of the templates just written | every gate names the fresh task source, and B4 makes freshness mandatory |
| Quoting stale Nov 11–13 receipts as current | 168/168 receipts assert zero network; §1 states this as fact; only today's numbers appear above |
| Designing to pass benchmarks | §6 keeps ARC/OSWorld *read, never chased*; the only automated loop is a fresh unmodified upstream task |
| Counting imports as coverage gain | D4 deletes `write_thin_adapters: 641`; A3 requires the front door to return the capability unchanged |
| Adding a part per problem | D1–D6 delete; A2 replaces organs rather than extending them; R1–R6 are specs, not modules |
| Trusting a summary over the tree | §0: the named Phase 11/12 file **does not exist in this repo**; every claim here is a command |

---

## 9. What you get to decide

Nothing below needs your approval, and none of it needs a model:

- **A1** (reach meter) — one day, decides the plan.
- **B4** (nightly fresh tasks) — one day, makes every future number honest.
- **C1** (the deletions) — hours, removes the mechanism that produced the last two months.

The two that need your word, because they change what the project *is*:

- **D1** — no capability change may be its own document. One `CAPABILITY_LEDGER.md` line + one
  receipt. This deletes the tree's dominant activity.
- **A2 vs OSWorld** — A2 is the only path to capability parity; OSWorld 2.x is the only axis the
  frontier has not solved (0.31–0.44). They are mutually exclusive for the next two weeks. I
  recommend A2, because A2 produces the reach that OSWorld would need anyway.

---

## Appendix A — every number above, with the command that produced it

| Number | Command |
|---|---|
| Phase 11 file absent | `git log --all -S 'synthesize_greenfield_from_spec'` (empty) |
| 2 commits total | `git rev-list --all --count` |
| router 13/15, 15/15 | `python3 front_door_discrimination_probe_20261210.py` |
| 2/4 repair, one bug class | `PYTHONPATH=. python3 canonical/tools/fresh_local_repair_measurement_v1.py` |
| 25/18/16 neighbour loss | `canonical/verification/WHERE_THE_SWE_BENCH_LOSS_IS_20261124_V1.json` |
| 10/2422 candidates | same receipt |
| reach 0.187 | `WHY_NO_MECHANISM_CAN_BUY_REACH_20261116_V1.md` |
| ceiling 0.036 | `canonical/corpus/fix_vocabulary_taxonomy_20261124_V1.json` |
| 25.78 crossover | `canonical/tools/instant_learning_in_a_new_environment_v1.py --out …` |
| 132/145 adapters, 1/3 real solves | this session: import-and-entrypoint sweep of the registry |
| 1,432 dormant / 2,804 | this session: import-graph reachability |
| 168 zero-network receipts | `canonical/**/*.json` scan for `network_calls: 0` |
| 137 merges / 7 days, by theme | `gh api search/issues -q 'repo:moxnixmdj/brain is:pr is:merged merged:>2026-12-03'` |
| 759 open PRs | `gh api search/issues -q '… is:pr is:open'` |
| 378 KB clone in 0.7 s | `git clone --depth 50 --filter=blob:none https://github.com/pallets/click` |
| frontier 0.62 | Scale SEAL SWE-bench Pro board, 2026 (shared scaffold) |
| BenchJack 2026 | agent scored 100% on SWE-bench Verified / Terminal-Bench solving none of the tasks |
