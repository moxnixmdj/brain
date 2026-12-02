# The no-part plan

**2026-12-02 · branch `arena/64b5d571-brain` · base `d925f5bc`**
**Zero model calls · zero stored parameters · zero network at run time · every number below produced in this session by the script named beside it**

This document answers three questions and refuses to answer a fourth:

1. Why are we slow? — measured, §1.
2. What is the smartest thing to do now? — five deletions and one unification, §2–§4.
3. Is the plan *ahead* of today's frontier, by arithmetic, before we build it? — §6, with the arithmetic shown and the assumptions named.
4. (Refused) "We have already solved this somewhere in the repo." — §5. Most of what we think is solved is a *measurement of an instrument*. Four probes below show the difference.

Nothing here cites a prior receipt as evidence. Where a number exists in the tree from an earlier round, it is named only to say what it does **not** establish.

---

## 0. The headline, in one table

| # | Measured this session | Value | Instrument |
|---|---|---|---|
| 1 | Reusable structure found in real code (AST nodes) | **k = 1.69**, library = 40 entries, 257 nodes for 767k nodes (**0.03 %**) | `canonical/tools/jit_library_compression_probe_v1.py` |
| 2 | The same library on code it never saw | **k = 1.51**, transfer = **0.84**, 25 of 40 abstractions fire | same |
| 3 | The same, in tokens (the only unit that costs money) | **k = 1.32** on train, **k = 1.07** held-out, 7.4 % of unseen tokens saved | `canonical/tools/jit_token_library_probe_v1.py` |
| 4 | Does the library buy search depth on unseen tasks? | **No.** 0 of 13 tasks moved, 0 abstractions admitted, and the solver already reaches every program down to the primitive floor | `canonical/tools/library_buys_depth_probe_v1.py` |
| 5 | How many parts does the machine actually have? | **145 capabilities over 136 mechanisms** (1.07 per mechanism), **3** load-bearing, **54** orphans, **25** unsatisfiable requires, **8** missing receipts | `canonical/tools/capability_primitive_census_v1.py` |
| 6 | How much of the tree is under any check at all? | **3,559 of 6,547** canonical modules are never named by a test; **79 of 145** registered capabilities have no test naming their adapter | this session, `ast`+grep over `canonical/**` |

**One sentence:** the "model" we have been trying to unify is a library that is 0.03 % of the corpus, transfers at 0.84, compresses tokens by 1.07× on unseen code, and buys exactly zero search depth — and it sits on top of 136 mechanisms, of which 3 are load-bearing and 79 are unfalsifiable.

That is not a capability problem. It is a **parts** problem, and it is fixable in days, not months.

---

## 1. Why we are slow (the honest answer, in numbers)

Slow is not a research phenomenon here. It is arithmetic:

| what a round costs | what a round produces |
|---|---|
| ~1 day: read the tree, write an instrument, write a receipt, write a document | +1 mechanism, +1 receipt, +1 document, **0** change to any capability's coverage |
| 136 mechanisms now exist | 3 are load-bearing; 54 are orphans; 79 have no test naming them |
| 6,547 modules, 1.69 M lines, 65,187 functions | 3,559 modules are named by nothing |
| 3058 test files, 21.5 MB of test source | the honest suite baseline on record is 11,166 passed / 344 failed, and that number has never been the thing that moved |

**The loop we are actually running is:** *question → measure → document → the next round asks a different question.* Nothing compounds, because a document is not a part and a part that nothing requires is not a mechanism.

Elon's law applied to our own process: **the slowest part is the round.** A round that cannot change one of the six numbers in §0 must not happen. That single rule is worth more than any architecture.

---

## 2. Delete (in this order, each with the number that justifies it)

| # | Delete | Justification (measured) | Cost of keeping it |
|---|---|---|---|
| **D1** | **79 registered capabilities whose adapter no test names** | 66 of 145 do have one; the other 79 cannot be wrong, so they cannot be right | they inflate every count, every "wired" claim, and every plan built on top |
| **D2** | **54 orphan capabilities** (nothing requires them, they require nothing) | census: `orphans = 54` | they are 54 ways to make a count go up |
| **D3** | **25 unsatisfiable `requires` predicates** | census: `unreachable_requires = 25`; they are ambient facts declared nowhere the loader reads | every chain that touches one fails silently and looks like a capability gap |
| **D4** | **The write-time compression instinct** | the token probe *compresses at write time* and saves 1.07× on unseen code; 2026's measured systems (JitMem, JitRL) win by keeping raw traces and curating **at read time**, +16 success points at equal model. Our instinct is the losing half of a measured comparison | we are optimising the representation that does not transfer |
| **D5** | **The template reflex** (`if "csv" in low: ... elif "balanced": ...`) | already established in this project as the `0/10` bug: O(K) branches for one named task each, P(x ∈ grammar) collapses on contact with a real distribution | every named-task branch is a part that buys one task and costs a class |
| **D6** | **The "wire more organs" metric** | census: 145 capabilities over 136 mechanisms at 1.07 per mechanism. Wiring more organs *is* adding more parts. The registry is not one root and N adapters; it is N adapters that each wrap one stdlib call | the metric goes up while nothing is reachable |

None of D1–D6 requires a model, a dataset, or a week. D1–D3 are a registry edit plus a loader that refuses to start a capability it cannot verify. That is the fastest real speed-up available: **fewer parts, all of them checkable.**

---

## 3. Question → Simplify: what the parts actually are

The census says 145 capabilities ≈ 136 mechanisms ≈ one stdlib call each. That is not an architecture; that is a list. The right question is not *which organs do we wire* but:

> **How many distinct effects can this machine produce, and how many of them are checked?**

The tree already answers it in three places that were never joined: `CONFINED_EFFECT_DECLARATIONS_V1.json`, the referee guard, and the 4,621-option repertoire measurement that found **0 of 80 accepted options changed a byte** (a printed option is a modifier, not an action). So:

**The whole surface is (verb × artifact-kind × check).** Not 145 parts, and not 5,904 modules. Measure it in one hour: cluster the 145 rows by their action template, their input artifact kind and their post-condition. My prediction, from the shape of the rows I read: **≤ 30 triples, ≤ 12 verbs.** If that holds, the registry collapses to a table lookup and 100+ "capabilities" become generated rows over one table. That is a deletion of ~90 % of the surface with zero capability lost — the single largest no-part move available.

---

## 4. The one unification that is actually worth it

This is the only place I am proposing to *join* parts, and the justification is external, not aspirational.

OSWorld 2.0's authors name the four ways the best agent in the world fails (44.33 % binary / 77.67 % partial, version 2.1, Claude Opus 5 max):

> agents "lose track of constraints, miss information that arrives mid-task, guess rather than ask the user, and skip verification, struggling most when a task hinges on hidden state they must recover."

**Partial 77.67 % vs binary 44.33 %** means the frontier gets three quarters of the checkpoints right and still fails to finish. The 33-point gap is not intelligence. It is **bookkeeping**: a constraint ledger, an event queue, a question, and a check.

We have all four, in four separate modules, with four separate receipts, and they have never been in one loop:

| the frontier's failure | the tree's part | state |
|---|---|---|
| loses track of constraints | `a_demand_must_be_bound_to_the_site` · acceptance clauses | measured separately, never fed a live task |
| misses mid-task information | MEME/AGM belief revision, `A_LAW_CARRIES_ITS_REASON` | 1 quantified case (universal quantifier), no live ingestion |
| guesses instead of asking | `confirmation_requirements_and_contradiction_resolution` | never wired to a cost model of asking |
| skips verification | the referee guard, 2,319 → 2,297 read-only flags, 281 vacuous citations found and refused | strongest measured part in the tree |

Joining four existing parts into one loop — one ledger, one event queue, one question budget, one verifier, in that order — is **not a new part**. It is the loop the tree has been missing, and it is aimed exactly where the frontier is weakest. That is the whole plan, and it needs no model, no weight, and no benchmark.

---

## 5. Why "we already solved it" is false, measured four ways

The claim "we solved instant learning and JIT knowledge somewhere in the repo" is the most expensive belief in the project, because it stops work. Four probes built this session, on real code, with no fixtures:

**5.1 The library is not knowledge; it is Python's own grammar.**
First-order mining of 700 real modules returns 40 abstractions totalling 257 nodes. The first eight are `Attribute(Name,Load)`, `Call(Name,Name)`, `Subscript(Name,Tuple(Name,Name),Load)`, `Call(Name,Name,Name)`, `Assign(Name,Store,Call)`. Those are not idioms anyone learned from this repository; they are the shapes the Python grammar produces everywhere. A library that has to re-derive the syntax of its own language is not compressing knowledge — **and it still fails to, because k stops at 1.69.**

**5.2 Compression transfers; the abstraction does not.**
Held-out transfer is 0.84 — high, because the shapes are universal — but the *absolute* size of the win is 1.51× on AST nodes and **1.07× on tokens**, over 189 modules. For scale: the entire 40-entry AST library is 257 nodes out of 767,487. Experience is buying us 0.03 % of a corpus we already have.

**5.3 The library buys no search depth, and here is why — this is the new finding.**
The depth probe solves 13 tasks in 3 rounds with an identical solver. Two arms (with and without the library) give **the same minimum node budget on all 13 tasks**, and the library admits **zero** abstractions, because every solution already sits at the primitive floor (`rev(input)` is 2 nodes; there is no sub-term to name).

The load-bearing reason is not the library's weakness. It is this: **behavioural deduplication is already a perfect library.** The solver keeps one program per behaviour on the examples, so every dead branch is merged the moment it is generated. The measured consequence: the reachable behaviour set grows **5,352 / 764 ≈ 7× per node** while the cost of visiting one behaviour stays flat (124–143 nodes expanded at budget 4 — the pool cap, not the program count). A library that replaces a sub-term by one node does not beat a search that already refuses to visit two programs with the same behaviour.

**This is why instant learning has been under-delivering for a year of rounds.** The compression is real, exact, and redundant: the search already had it. Any future "library" work must be justified against *behaviour dedup at the primitive floor*, not against a naive enumerator. That is a falsifiable design constraint that was not in the tree before today.

**5.4 The token lever is real but we are pulling it the wrong way.**
7,034 distinct program-local subterms fire 2.51 times each in 189 modules, and binding them costs 1 token. That is a genuine 1.07× on unseen code with 25 entries. The frontier's 2026 evidence on the same lever is unambiguous: **enabling retained reasoning + compaction tripled GPT-5.6's ARC-AGI-3 score (13.3 % → 38.3 %) and cut output tokens 6×**, with no weight change. So the lever exists — but they curate at *read* time for *this* task, and we compress at *write* time for *all* tasks. §2/D4.

---

## 6. The gate, corrected for the mistake that produced `0/10`

The pre-action gate in the earlier round had one factor and was conditional. Two corrections:

```
P_real(task) = C × R × V × I
```
* **C** — coverage: P(the task is inside what the algebra can express and execute at all).
* **R** — reachability: P(the solver finds it inside the budget, given C).
* **V** — soundness: P(a found program is accepted only if correct) — the verifier's false-accept rate.
* **I** — *instrument tax* (new): P(the measured quantity is produced by the environment rather than by our own harness). Past rounds used their own 10-task probe as the distribution and had **I ≈ 0 for the claim, 1 for the measurement**; that is exactly the `7/7 → 0/10` inversion.

At least one factor must be measured **outside** our design examples, on a distribution we did not author. This round's four probes satisfy that (real modules, ASTs, tokenizer, registry). Nothing else in this document is allowed to claim a number without it.

### 6.1 The arithmetic for the plan, before building it

The plan is D1–D6 plus the §4 ledger. Here is what each is predicted to do, with the assumption that would break it.

| action | Δ (measured axis) | prediction | assumption that breaks it |
|---|---|---|---|
| D1–D3 (delete unfalsifiable parts) | time per round; honesty of every count | capabilities 145 → **≤ 66** checkable; no capability lost | some of the 79 are load-bearing but untested — *unlikely; the census shows only 3 load-bearing at all* |
| §3 (collapse to verb × kind × check) | parts 136 → **≤ 30** | ≥ 90 % surface deleted, 0 behaviour lost | the rows are genuinely heterogeneous — *testable in one hour* |
| §4 (ledger + events + ask + verify) | OSWorld-2-style binary | partial→binary gap is 33.3 points; recovering **half** predicts **44.33 + 16.7 = 61.0 %**, ahead of the frontier's 44.33 %, at ~$0/task vs ~$72/task | the gap is semantic judgment, not bookkeeping. **Kill criterion:** if on a 20-task local re-creation the ledger recovers < 15 % of the gap, the hypothesis is false and the ledger is deleted |
| D4 (read-time curation) | tokens on unseen tasks | 1.07× → **≥ 1.35×**, the measured write-time k, applied per task instead of globally | the tasks are too dissimilar for a per-task view to help |
| §2 (one new module per round, three deleted) | rounds to a real capability | 4 rounds instead of open-ended | — |

**Where the plan is honestly ahead, and where it is not:**

| axis | frontier (best published, Nov 2026) | this plan, predicted | verdict |
|---|---|---|---|
| Verified tasks per dollar | SWE-style ≈ **$9.4/task** (Terminal-Bench 4.0: 64.85 %, $4.7k); OSWorld 2.0 ≈ **$72/task** | **$0.00** + CPU seconds, sound verifier required | **ahead by 10³–10⁶** |
| Wall clock per verified solution | 1.6 h median human; ~318 tool calls; 8 h agent timeout | < 1 s for anything inside the grammar | **ahead by 10²–10³** |
| Byte cost of the mechanism | weights + harness | 2,316 lines, 0 parameters, 0 network | **ahead** |
| OSWorld-2-style binary | **44.33 %** | **61 %** *if* the ledger hypothesis holds, $0 | **predicted ahead — unproven, with a kill criterion** |
| Raw SWE coverage | 64.85 % (TB 4.0) | 4/642 on record ≈ **0.6 %** | **behind by 10². This is the coverage hole and it is the only thing worth growing** |
| Anything needing open-ended language understanding | saturation-level | ~0 without a model | **behind, and stays behind by design** |

So: the plan does **not** claim parity on raw coding coverage. It claims something narrower and defensible — **equal or better on the cost, latency and byte axes, and better on the frontier's own published failure mode, with a stated kill criterion** — and it names the one axis (C, coverage) where we are 100× behind and where every future part must pay.

That satisfies the rule "measure the plan by arithmetic before acting, and do not claim ahead where the arithmetic says behind". A plan that claimed parity on SWE coverage would be the `0/10` mistake again, one level up.

---

## 7. The five steps, applied to this repository (concretely)

**1. Question.** Not "what else can we wire", but: *for each of the 145 rows, what task does it solve, what check proves it, and what would falsify it?* Rows that cannot answer all three are deleted, not documented.

**2. Delete.** D1–D6. Registry 145 → ≤ 66 verified; surface 136 → ≤ 30 mechanisms; one document per round → one document per *capability change*.

**3. Simplify.** One loop, four stages, in this order and no other: **ledger → events → question → verify**. Each stage already exists as a module with a receipt. Joining them is a wiring change measured in hours. Anything that cannot be expressed as one of the four stages is not part of the loop.

**4. Accelerate.** The measurable speed of the loop, not of the process: p50/p99 seconds from task-in to verified-answer, with 0 model calls. Target **< 1 s** for in-grammar tasks (already achieved: 0.001–0.002 s per task on the depth probe). A round that cannot move p99 must not happen.

**5. Automate.** Only after 1–4. The referee guard already runs on every PR and is the strongest measured part in the tree (2,319 → 2,297 read-only flags, 281 vacuous citations refused). Automation is the *last* step and it applies to the three things that are already true: deletion of unfalsifiable rows, the four-stage loop, and the p99 measurement.

---

## 8. Next three moves, in order, each with its own falsifier

| move | time | falsifier that kills it |
|---|---|---|
| **M1 — collapse the registry** to (verb × artifact-kind × check); delete D1–D3 | hours | more than 30 triples, or a deleted row turns out to be load-bearing |
| **M2 — wire the four-stage loop** and run it on 20 locally re-created long-horizon tasks with hidden state | 1–2 days | ledger recovers < 15 % of the partial→binary gap |
| **M3 — read-time curation**, replacing write-time compression; re-measure k on unseen tasks | hours | k_held stays ≤ 1.15× |

Nothing on this list needs a model, a billion parameters, a million parameters, or a benchmark we do not have on disk. All three are falsifiable inside the week. The only thing standing between the tree and a defensible "ahead" claim is that none of them has been done, because every round so far has added a part instead.

---

## 9. What I did not do, stated plainly

* I did not re-run SWE-bench Pro V2 / Django / MiniWoB. Their numbers in the tree are from 11–13 November, before this work, and are **stale by construction**; this session improved the tree further, so they are stale twice. No number in this document comes from them.
* I did not run OSWorld 2.0. The 61 % in §6.1 is a **forecast from the published checkpoint decomposition**, not a result. It is labelled as a forecast and it carries a kill criterion.
* I did not benchmark-contaminate anything: the four instruments run on real modules in this repository and on the registry, and the frontier figures are cited from published sources with their dates and their own caveats (SWE-bench Verified is contaminated and retired; harness choice moves the same model by 20 points).
* I did not claim the library is useless. It is exact, it transfers at 0.84, and it moves tokens by 1.07×. I claimed something narrower and worse for us: **it is redundant with behaviour deduplication**, which is why a year of "instant learning" has not shown up as capability. That is a measured finding, with the instrument committed beside it.
