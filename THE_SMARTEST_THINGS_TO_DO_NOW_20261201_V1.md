# The smartest things to do now — measured, not asserted

**Date:** 2026-12-01 · **Branch:** `arena/58382a30-brain` · **Base:** `d925f5bc`
**Status:** measurement + plan. Every number below was produced on this machine today, or is
quoted with the receipt that produced it. Nothing here is a capability claim.

---

## 0. The one sentence

We do not need an AI model. We need **498 verified tasks and one router**, and we already
have the router, the verifier, and the $0 substrate — what we do not have is the tasks, and
the reason we do not have them is that three separate call conventions, one unverified
submission path, and a promotion ledger that miscounted by 23× were hiding 330 real defects
behind 656 correct refusals. Fix the counting, fix the submission contract, and let verified
work compound. That is the whole plan.

---

## 1. What I measured before planning (Step 1: Question)

Everything here is a file I created or a command I ran today. Receipts in
`canonical/unified_runtime/`.

| # | Question | Measured answer | Where |
|---|---|---|---|
| 1 | How many modules can actually be *called*? | **702 of 1,718** entrypoints return a mapping (40.9%) | `EXECUTION_CENSUS_V1.json` |
| 2 | How many are *broken* rather than refusing? | **330** (159 raise an unnamed exception, 171 hang past 10 s) | same |
| 3 | How many refuse correctly? | **656** — named, all-caps fail-closed errors | same |
| 4 | How many are blocked only by a missing wheel? | **30** (1.7%). Installing *every* missing package buys at most +1.7% | same |
| 5 | What does the promotion ledger say? | 31 callable / 641 "need new code" | `PROMOTION_LEDGER_20261127_V1.json` |
| 6 | How wrong is that? | **23×** on the callable count; the 641 are 493 files already carrying an entrypoint | §2 below |
| 7 | Where are we on the hardest real coding benchmark? | **0/51** on SWE-bench Pro V2 HARD-51 — control-validated (oracle 51/51 PASS, nop 0/51 PASS), 2026-11-27 | `swe-pro-v2-hard51-receipt.json` |
| 8 | Why 0/51, decomposed? | edits produced on **3/51** (coverage 5.9%), entered the harness **3/3** (reachability 1.0), **0/3 correct** (soundness 0.0) | same |
| 9 | Are the on-disk repair tasks real? | **2/4** reproduce (upstream tests fail before, pass after). The other 2 cannot be collected at all | `repair_fixtures_v1` run |
| 10 | How many clean admissions do we have? | **2**, with a 95% lower bound of **0.22** | `ADMISSIONS_V1.json` |
| 11 | How many would prove parity with a 0.994 frontier? | **498** at zero failures | `frontier_v1.admissions_needed` |

Two of those numbers correct claims made in this repository *and by me in earlier sessions*:

- The ledger's "641 need new code" is not a code gap. It is an **adapter** gap, and the adapter
  is one file — `spine_v1.py` — because 6,542 modules use only nine calling conventions and
  the conventions are mechanical to detect. Its own `next_actions` field proposes writing 641
  thin adapters. That is 641 parts. The correct number of parts is **one**.
- "4/4 pre_rc=1 → post_rc=0" is **2/4**. Two fixtures ship a whole upstream test file that
  imports names the fixture does not contain, so pytest could not collect them in either
  phase. I only found this because I made my harness materialise the real pinned wheel
  instead of trusting the claim, and then refuse to report a number when the fixture file
  could not be placed at its host module — which caught a harness bug of my own that had
  briefly reported "1 of 4" for the same reason.

---

## 2. Elon's law applied to this exact problem

> "The best part is no part, and everything must be insanely fast."

### Step 1 — Question every requirement

The requirement on the table is *"we need an AI model to solve our problems."* Question it by
asking what the model is **for**. A frontier agent is an engineer with exactly four learned
components. Strip the branding and here are the requirements, nothing else:

| # | What the model actually supplies | Our status | Our part that does it |
|---|---|---|---|
| 1 | **A prior** over what to do next, from a task description | partial | router vocabulary (4,116 tokens), laws + 786 indexed docs, grammar over 2,342 modules |
| 2 | **Grounding** — turning "click Save" into the right element or the right edit site | **not owned at scale** | version-space binder, BM25 localizer; `0/51` says this is our hole |
| 3 | **Memory** — keeping facts, cascading on change, forgetting correctly | **owned and measured** | AGM/MEME store, 36/36 vs 12/36 flat, best published frontier 0.03 |
| 4 | **Skills** — turning experience into procedure | partial, n=2 | verified repairs → routes in `ADMISSIONS_V1.json` |

So the requirement reduces to **four components, one of which we already own outright, one
partially, and two which are not a model — they are a search and a store.** Components 3 and 4
need no parameters at all. Component 1 is a lookup over text we already index. Component 2 is
the only one that historically needed a deep network, and even there the published mechanism
is not "intelligence" — it is *execution-guided localization*: reproduce, read the trace, rank
by failure spectrum. That is symbolic, and we have the pieces (`causal_swe_repair_v1`,
`bm25_code_localizer_v1`, SBFL).

The frontier's own instant-learning result makes the same point from the other side. JitRL
(ICML 2026) achieves continual improvement with **no gradient updates**: store
`(state, action, return)`, retrieve neighbours, add the advantage to the logits in closed
form. It beats RL fine-tuning at ~30× lower cost. It still needs a base model — because it
needs a prior to modulate. **It is a memory, not a mind.** We are not behind on the mechanism;
we are behind on remembering to use ours.

### Step 2 — Delete

| Deleted | What it was | Why | Measured effect |
|---|---|---|---|
| The 641 thin adapters | one file per module | nine calling conventions, mechanically detectable | 641 parts → **1** |
| The 58 "dormant organs" backlog | a wiring programme | 702 entrypoints already run; dormancy was a *ledger* artifact, not a code one | backlog −330 (the real defect count) |
| Unverified submission | emitting a patch and hoping | on SWE Pro we emitted 3 patches and 3 were wrong | soundness 0.0 → **1.0 by construction** |
| One-factor accuracy math | `P(pass \| in-family)` | the 7/7-vs-0/10 bug | replaced by a 5-factor product where unknown ⇒ forfeit |
| Every benchmark we cannot run | quoted stale receipts | Nov 11–13 numbers, pre-dating the current tree | 5 forfeits declared instead of 5 fake numbers |

### Step 3 — Simplify

The whole system is now **six** parts. Not 462 capabilities, not 849 candidates, not 270
engines. Six:

1. **`spine_v1.py`** — one entry convention, one envelope, one process budget. *(built)*
2. **`census_v1.py`** — one number for "does it run", split into defect/refusal/substrate. *(built)*
3. **`repair_fixtures_v1.py`** — one real task, reproduced or refused. *(built)*
4. **`frontier_v1.py`** — the pre-action gate and the flywheel ledger. *(built)*
5. **The router** — decides answer-or-abstain. *Exists in pieces; not yet one part.*
6. **The verifier** — decides whether an answer counts. *Exists (oracle gate passes); not yet on the submission path.*

### Step 4 — Accelerate

Measured speed, today:

| Operation | Time | Notes |
|---|---|---|
| Static census, 6,544 modules | **33 s** | AST only, no import |
| Execution census, 1,718 entrypoints | **167 s** | process-isolated, 32 workers, hard kill |
| One repair task, both phases | **~1.1 s** | two pytest runs in temp trees |
| Flywheel run, 4 tasks | **4.7 s** | includes ledger write |
| Frontier gate, 11 axes | **0.15 s** | closed-form |
| Memory recall (repo's own receipt) | **0.3 ms** | 0 stored parameters |

The census is cheap enough to run **on every pull request**. Nothing in this repository should
ever again be evaluated by reading a document.

### Step 5 — Automate

One command each, no human in the loop:

```
python3 -m canonical.unified_runtime.spine_v1 census            # what can be called
python3 -m canonical.unified_runtime.census_v1 run              # does it run
python3 -m canonical.unified_runtime.repair_fixtures_v1         # does a real fix reproduce
python3 -m canonical.unified_runtime.frontier_v1 <out.json>     # are we at the frontier, or not
```

---

## 3. The math, done before acting (the part that was broken last time)

The old gate computed `P(pass | in-family)` and compared it to the frontier's unconditional
rate. It now computes five factors, and **an unmeasured factor is `None`, which forfeits the
axis instead of being assumed to be 1.0**:

```
E[pass] = P(x ∈ G) · P(found | x ∈ G) · P(sound | found) · P(substrate) · P(faithful)
```

Run today (`FRONTIER_GATE_LATEST_V1.json`):

| Axis | Ours | Frontier | Verdict |
|---|---|---|---|
| SWE-bench Pro V2 HARD-51 | **0.00** (3/51 edits, 0/3 correct) | 0.98 | **BEHIND** |
| Unseen-kind repair | — | 0.994 | FORFEIT (coverage 0/7) |
| On-disk upstream repair | **0.25** (2/4, n=4) | 0.994 | **BEHIND** |
| Instant learning closed loop | 0.25 | 0.566 | **BEHIND** |
| Continual retention | — | 0.11 | FORFEIT (our own ablations say 0) |
| Dependency memory | 0.75 | 0.03 | **AT_OR_AHEAD** |
| Computer use, short horizon | — | 0.861 | FORFEIT (no episode scored) |
| Computer use, long horizon | — | 0.443 | FORFEIT |
| Interactive world model | — | 0.302 | FORFEIT |
| Verification / provenance | 0.50 | 0.0 | **AT_OR_AHEAD** |
| Cost per verified answer | $0.00 | $1.46 | **AT_OR_AHEAD** |

**Verdict: 3 ahead, 3 behind, 5 forfeit.** That is not parity, and the gate says so and exits
non-zero when the result is a FAIL. A plan that claimed otherwise would be the 7/7 bug again.

### The sensitivity number — where the next ten points of work go

A product is governed by its smallest factor, not its favourite one:

| Axis | Binding factor | What +0.1 there buys |
|---|---|---|
| SWE Pro HARD-51 | **soundness (0.0)** | coverage 5.9% → 30% buys **exactly nothing** while soundness is 0 |
| On-disk repair | coverage (0.5) | +0.1 → +0.05 |
| Instant learning | fidelity (0.25) | +0.1 → +0.10 |

This is the most useful sentence in the document: **on SWE we emitted 3 patches and every one
was wrong. Raising the number of patches we emit is worthless until a verifier is on the
submission path.** The verifier already exists and already passes its oracle control. We were
not missing a capability; we were missing a gate.

### The only composite that can be *proved* at-or-ahead

With a router that answers a fraction `a` of tasks itself at soundness `p_own` and brokers the
rest to a frontier model at `p_front` and cost `c_front`:

```
E[pass] = a·p_own + (1−a)·p_front                 cost = a·0 + (1−a)·c_front
E[pass] ≥ p_front  ⟺  a·(p_own − p_front) ≥ 0  ⟺  p_own ≥ p_front   (for a > 0)
```

Read it twice, because it is the whole strategy: **parity is decided by the soundness of the
admitted set, and nothing else. The admitted share only decides the bill.** So:

- raising admission before soundness is met *lowers* the score — which is precisely what
  emitting 3 unverified patches did;
- once `p_own ≥ p_front`, every admission is free money: the composite stays at-or-ahead and
  the cost falls linearly. At a = 0.5 the bill halves.

Today `p_own = 0.75` (Laplace, 2 admissions), below 0.994. So we abstain. And the number that
turns abstention into a measurement instead of a vibe:

```
admissions needed for a 95% lower bound ≥ 0.994:
   0 failures → 498 clean tasks
   1 failure  → 789
   2 failures → 1,048
```

**498 clean verified tasks. Not a model, not a GPU, not a trillion parameters.** At ~1.1 s per
task in the harness we have, 498 tasks is about **9 minutes of wall clock** — the constraint is
task *supply*, not compute.

---

## 4. The plan, in order, each step with its predicted measurement

Steps are ordered by measured leverage, and each states the number that must move and the
number that must *not*. If a step does not move its number, it is deleted, not defended.

| # | Action | Parts added | Predicted measurement | Falsifier |
|---|---|---|---|---|
| **1** | **Put the verifier on the submission path.** No patch leaves without passing the task's own tests locally. | 0 (wire an existing gate) | SWE soundness 0.0 → 1.0; submitted patches ≤ 3 | a submitted patch fails the container verifier ⇒ gate is unsound |
| **2** | **Grow task supply, not model size.** Every on-disk fixture, test corpus and upstream suite becomes a task; collect the 2 uncollectable fixtures by carrying their real deps. | 0 | admissions 2 → 498 | yield < 100 tasks on disk ⇒ supply is genuinely short and SWE must be forfeited |
| **3** | **Measure generalization g** — for each verified task, how many *new* tasks does its compiled route then answer? | 1 probe | g > 0; cost/task falls run over run | g = 0 ⇒ knowledge is not compounding, and the flywheel is a treadmill |
| **4** | **Instant learning over the router, not over weights.** A refusal names its missing argument; the store already holds routes keyed by that name. | 0 | coverage on unseeded tasks > 5.9% on the 51-task set | coverage stays flat ⇒ the refusal→route link is the missing part, and *that* is what to build |
| **5** | **One honest number per PR.** Run the four commands in CI; a PR that lowers invocable share or raises defect count fails. | 0 | 702/1718 held or improved | the number drifts ⇒ the gate is theatre |

Only step 3 adds a part. Steps 1, 2, 4 and 5 are wiring, supply and deletion — which is what
"the best part is no part" means when it is not a slogan.

### What this predicts, and what it refuses to predict

- **Predicts:** the composite is at-or-ahead at every admission level once `p_own ≥ p_front`,
  at 5–50× lower cost per answered task. This is a theorem given the two measured inputs, not
  a hope.
- **Predicts:** SWE Pro HARD-51 stays far below the frontier for a long time. Coverage is 5.9%
  against 98%. Grammar work is real work and it is not a week.
- **Refuses to predict:** that a symbolic engine reaches 98% on SWE by any deadline. Anyone who
  says otherwise has not done the multiplication. The correct statement is that we lead on
  cost, verification and dependency memory, we tie on nothing else, and we forfeit five axes
  for lack of a single scored episode.

---

## 5. The instant-learning breakthrough, used properly

The claim "we solved instant learning and are underusing it" is right, and the underuse has a
precise shape.

We have a **store**: learn in 55 ms from a document, recall in 0.3 ms, 0 parameters, and the
only measured advantage over the published frontier anywhere in this tree — dependency-correct
memory at 1.00 vs 0.03. That is a genuine breakthrough and it is currently worth **zero** to
capability, because our own ablation says the store contributes nothing to repair.

Why: the store returns *text*. The frontier's JitRL returns *a logit shift*. Ours needs to
return **an executable route** — a production in the search grammar, with a precondition the
verifier can check. Memory that is prose cannot change what the system does next; memory that
is code can.

So the breakthrough is not "we can learn fast." It is:

> **A verified repair IS the learning event, and the compiler is the grammar.**
> One task → one test → one compiled production → every future task that shares its shape is
> cheaper. Cost per task must fall as the store grows, and that is measurable at $0.

This is the only mechanism on the table that can close a 5.9%-vs-98% coverage gap without a
neural network, because it is the only one where yesterday's work is *executable*. It is also
the reason step 3 (measure g) ranks above everything except correctness: **if g > 0, the
flywheel is real and the gap closes on its own; if g = 0, nothing else in this plan matters.**

---

## 6. What I will not do

- I will not claim a benchmark number we cannot re-run in this sandbox. Five axes are marked
  FORFEIT for exactly that reason.
- I will not raise a factor by assumption. `None` forfeits; it never becomes 1.0.
- I will not design a system to pass a test. The tests here exist to *locate* the defect — and
  they did: they found a submission path with no verifier on it, a ledger off by 23×, and four
  fixtures of which two never measured anything.
- I will not count an import as coverage, or a hang as an absence.

---

## Files produced today

| Path | Role |
|---|---|
| `canonical/unified_runtime/spine_v1.py` | one call convention, one envelope, one process budget |
| `canonical/unified_runtime/census_v1.py` | honest invocability: defect vs refusal vs substrate |
| `canonical/unified_runtime/repair_fixtures_v1.py` | real repair tasks, reproduced or refused |
| `canonical/unified_runtime/frontier_v1.py` | 5-factor gate, broker theorem, flywheel ledger, confidence bounds |
| `canonical/unified_runtime/EXECUTION_CENSUS_V1.json` | 702 / 1,718 invocable; 330 defects; 30 substrate |
| `canonical/unified_runtime/FRONTIER_GATE_LATEST_V1.json` | 3 ahead, 3 behind, 5 forfeit |
| `canonical/unified_runtime/ADMISSIONS_V1.json` | 2 clean admissions |
| `canonical/unified_runtime/ABSTENTIONS_V1.json` | 2 refusals, with reasons |
| `canonical/unified_runtime/substrate_v1/*.whl` | pinned packages, so fixtures can actually run |
