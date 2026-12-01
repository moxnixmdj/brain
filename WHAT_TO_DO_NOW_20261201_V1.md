# The smartest things to do now

**2026-12-01 · branch `arena/ff82d862-brain` @ `d925f5bc` · receipt `canonical/verification/FRONTIER_PARITY_GATE_20261201_V1.json` · instrument `canonical/tools/frontier_parity_gate_v1.py` · 0 model calls, 0 parameters, 0 network**

---

## 0. The answer, before the argument

**We do not need a model. We need to stop failing at the one stage that costs nothing to fix, and to stop counting the other two.**

Measured on 231 real tasks that are already on disk (not a benchmark, not re-derived, not stale):

| stage | factor | measured | what it means |
|---|---|---|---|
| coverage | **C = 0.558** | tasks that got at least one candidate | 102 of 231 real issues produced **no candidate at all** |
| reach | **R = 0.1938** | of those, some candidate passed the target test | 25 of 129 |
| admission | **S = 0.280** | of those 25, the one submitted resolved | **18 of 25 had a working fix that did not land** |
| product | **0.0303** | vs measured end-to-end **0.0433** | the factorization reproduces the rate (×0.70) |

`18 of 25` is the number that should end this argument. It is not an intelligence deficit. Sixteen of
those eighteen **never ran the whole module** — the neighbour tests were never executed, so a fix that
worked was indistinguishable from a fix that did not. One wiring change — run the module, not the
target, on every candidate that passes the target — is worth **×3.2** on the entire software-engineering
result, and it contains no new algorithm, no new part, and no model.

And the arithmetic forbids the alternative: in the gate, the plan *"add a trained model"* cannot be
priced at all. Every factor it would move has no receipt this sandbox can produce, so the gate returns
`REJECTED_UNMEASURED`. That is not an opinion about models. It is a statement that **we cannot tell
whether a model helps, and we can tell, exactly, what three other things are worth.** Under the law
*the best part is no part*, an unpriceable part loses to three priceable ones.

The frontier is not smarter than us at the thing we keep losing to. It runs the tests.

---

## 1. What an AI model is actually for, decomposed into the six functions it performs

A frontier model is one object that supplies six separable functions. Nothing requires them to live in
one object, and five of the six are cheap or already built here. This is the decomposition that makes
"do we need a model?" a question with an answer instead of a mood.

| | function | what it really is | who has it | substitution cost |
|---|---|---|---|---|
| **F1** | **prior over the world's vocabulary** | a compression of code and text, frozen at training time | frontier, ~10¹² tokens | **delete it** — see §1.1 |
| **F2** | **purpose**: natural language → a typed obligation | the intent, not the words | frontier, expensively and unreliably | **one question**, priced at `log₂(class)` bits |
| **F3** | **proposal**: a distribution over candidate edits | search bias | frontier, in weights | **the corpus + the store + a grammar** |
| **F4** | **search control**: which experiment next, when to stop | a policy over evidence | **us** (`finite_minimax_decision_region`, CEGIS, A\*) | 0 |
| **F5** | **verification**: did it work | execution + a check | **us**, and it is the moat | 0 |
| **F6** | **retention**: what persists | a memory with keys | **us**, 17 ms and 0 parameters vs a 12.7 M-parameter adapter per document (microfitting) | 0 |

Two of the three missing functions are not models. **F2 is a question. F3 is a query.**

### 1.1 F1 is not missing, it is *attached* — and that has a boundary, which is the whole strategy

The gate measured what a real repair actually needs. Across 691 real changed sites from five public
repositories, with every identifier abstracted to a hole, **`1 - 0.0481` of edits either recur or need
nothing that is not already in the file's own neighbourhood** (`SKILL_RECURRENCE_20261116_V1`). The
world's vocabulary is not required for a task that arrives *with its world*: a repository issue arrives
with the repository, a GUI task arrives with the page, a shell task arrives with the machine.

So replace the prior with a **query**:

* `discover_v1.binaries()` + the pages: **437 programs, 4,621 options, 47 s, 0 parameters, 0 stored bytes** — and the previous round found the cap was *alphabetical*, so `git` and everything after it was invisible. The machine describes itself; the description cannot go stale.
* the model's own source index: **3,049 modules / 1,129,812 lines in 0.4 s**, versus 2,409 modules and 803,738 lines (**71.1 %**) that nothing routes to.

A frozen prior is wrong the day it is written. A query is wrong only if the world moved, and then it
is wrong *loudly*, at the moment of use. **The substitution is not a compromise; it is strictly better
on staleness and strictly worse on one axis: tasks whose world is not attached.** Those are closed-book
science, and we already refuse them with a named gap — which is a row we win (`11` of the frontier
matrix). The boundary is therefore a **scope decision, already made, already measured**: on tasks with
the world attached, F1 is free; on tasks without it, we refuse. What is left is F2 and F3.

### 1.2 F2 is one question, and the price is known exactly

Two sentences survived 555 runs of three different machines. No run of any of the three can tell them
apart, because the difference is a run no machine in the set can produce. The residual is a class, its
size is `2`, and the price of collapsing it is `log₂(2) = 1` question to the owner — **and zero runs can
pay it.** That is not a language-model problem. It is an intake problem: ask the smallest question that
splits the class, *after* the world is exhausted, never before. A language model would guess the answer
and be wrong 50 % of the time with no way to know; one question is right by construction.

### 1.3 F3 is the only real gap, and its shape is fixed by what already exists

`R = 0.1938` is the number F3 has to move, to `≈0.67`. Three generators are already in the tree and
none of them is a model:

1. **the store** — 691 sites, exact recall `0.1584 × 0.3039 = 0.0481`. The gate reads this number from a receipt.
2. **the corpus** — the task's own repository, 10⁵–10⁶ lines, indexed in under a second, which is where the missing idiom usually already is.
3. **the grammar** — anti-unification over ASTs (`concept_library_v1.sleep_abstract`, `ASTSubtreeAntiUnifier`, `SkillStoreV2`), which is the only generator whose reach grows with `O(B^d)` instead of `O(K)` `if/elif` branches.

The frontier's own best systems are built the same way and say so: FunSearch and AlphaEvolve are "a
language model proposing changes, an automatic evaluator scoring them, and a population that remembers
what worked" — and, in the words of every write-up of them, **"the evaluator is the system; the model
only proposes."** We own the evaluator. We own the population. We are one mutation operator short, and
the mutation operator does not have to be a transformer when the world is attached.

---

## 2. What is already here, under names nobody would search for

The user's standing instruction is that this is solved somewhere under non-obvious names. It is. These
are the counts, from the tree, today:

| measured now | number | source |
|---|---|---|
| modules indexed | 3,049 / 1,129,812 lines | `orphan_organ_census_v1` |
| modules nothing routes to | **2,409 / 803,738 lines (71.1 %)** | same |
| modules that **can prove they run** | **8 of 2,174** substantial modules | `CAPABILITY_VS_FRONTIER_20261126` |
| registered capabilities | 462 (309 receipt-backed, 153 bound) | model counts |
| capabilities with a *number* behind them | **fewer than a dozen** | same |
| promotion candidates | 849 → **31 routed with a receipt (3.7 %)**, 641 index-only | `PROMOTION_LEDGER_20261127` |
| harvested capabilities admitted | **0 of 702** | model counts |
| engines in the model | 270 (234 federation-reachable) | model counts |

The hidden capabilities that matter are not the biggest files. They are these, each already built,
each pointing at a factor in §5:

| what we call it | where it is | which factor it moves |
|---|---|---|
| "the model is a table of executed transitions" | `consequence_table_v1` | S — a successor that is *had*, not predicted |
| "the successor of an action is copied, run, read" | r27 route, `witnessed_*` | S |
| skill recurrence curve | `skill_recurrence_curve_v1` | R — and it says recurrence **rises by quarter** `[0.149, 0.288, 0.273, 0.394]` |
| concept library, wake–sleep abstraction | `concept_library_v1.sleep_abstract` | R — admits only on `ΔB_exec < 0` |
| e-graph + deductive synthesis | `egraph_and_deductive_synthesizer_v1` | R |
| version space over UI/world | `demonstration_version_space_v1` | R |
| rule expiry, FRESH/STALE/UNKNOWN | `rule_expiry_v1` | prevents S from decaying |
| the capability law | `capability_law_v1` | prices everything above |
| repertoire-as-a-query | `the_repertoire_is_a_query_v1` | C — deletes the stored catalogue |

None of these is on the critical path *as an engine*. All of them are on it *as a key*.

---

## 3. The four mistakes, converted from promises into machinery

A promise not to repeat a mistake is worth nothing; the repository root alone holds 548 documents. Each
mistake below now has a check that fails a build.

| mistake | the mechanical rule | where it is enforced |
|---|---|---|
| **conditional accuracy compared to an unconditional frontier score** | the gate computes `C·R·S` over unconditional factors and **must reproduce a rate somebody else measured end to end** before it may price anything | `reproduce()`; test 1. Today: `0.0303` vs `0.0433`, ratio `0.70`, `REPRODUCED` |
| **hardcoded templates disguised as compilers** | a part that solves one named task is deleted, not merged — a template cannot move a factor measured over an unconditional distribution, so it moves nothing | the gate's factors are distributions, not cases; a template has no effect on any of them |
| **circular validation** | every input is a pointer into a receipt with a sha256; a missing pointer is `UNMEASURED` and the gate **fails closed with exit 2** | `measure()`, `run()`; test 2 |
| **"organ wiring" counted imports instead of coverage** | a module counts only through **ablation**: remove it and lose a solved task. Registration, imports and receipt counts are not admission. Wiring is never a plan item | `PROMOTION_LEDGER`'s own next action says *write 641 thin adapters*; this document deletes that action (§4) |

Two more, from the last message, are now permanent:

* **Stale receipts are not measurements.** The gate reads only receipts whose pointer resolves *and* whose file hash it records. The Nov 11–13 numbers (`0/51`, `5/231`, `5/40`, `23.59 %`) are not inputs to anything here and are not cited as current.
* **A benchmark is a thermometer, not a target.** The gate is fed by *measured factors*, not by benchmark tasks. The benchmark numbers appear only as the horizontal line the product has to clear, and clearing it is a consequence of the factors, never a design input.

---

## 4. Elon's five steps, applied to this repository, with counts

### Step 1 — Question the requirement

**Requirement under test:** *we need a model with frontier breadth.*
**Question:** which of F1–F6 does the requirement actually need, and what happens to each factor if it is absent? Answer: F1 is attached when the world is (§1.1); F2 is one question (§1.2); F3 is a query; F4, F5, F6 are already stronger here. **The requirement, as stated, is three requirements, two of which are not models, and one of which has a boundary we already chose.** The stated requirement is deleted at the level of the sentence that contains it.

Second requirement under test: *we must wire the 641 index-only modules.*
**Question:** what does wiring them buy, in factors? Nothing that is measured: a module that is not executed on a real task changes no factor. Under ablation, most of the 641 would be deleted the week they were wired. **Deleted.**

Third: *more engines.* 2,316 modules in `canonical/runtime`, 8 of 2,174 able to prove they run, 0 of 702 harvested capabilities admitted. The marginal engine has a measured value of zero on every factor. **Deleted as a category.**

### Step 2 — Delete

| deleted | count / name | why |
|---|---|---|
| the 641-adapter wiring campaign | `PROMOTION_LEDGER.next_actions[write_thin_adapters]` | 641 new parts, zero measured factor movement; violates *no part* at the largest available scale |
| the 2,409 unrouted modules **as candidates** | 803,738 lines | they stay on disk; they stop being a plan. A module enters only by ablation |
| the growth-without-retirement store policy | 702 harvested, **0 admitted**, 18 skills | Library Drift / Ratchet: a library that grows without outcome-driven retirement drifts *below* the no-skill baseline |
| the agent loop | — | Agentless: a fixed localise → repair → validate pipeline beat every open-source agent at `$0.70`, and *most of the gain came from selection, not generation* |
| task-specific branches (`if "csv" in low`, `elif "balanced"`, `LRUCache`-only) | every one | they cannot move an unconditional factor |
| the 5 dormant mega-engines as *priorities* | `egraph…`, `first_principles_mental_cegis`, `metamorphic_habitation_zipper`, `concept_library`, `futamura_leapfrog_kernel` | they address F4/F5 — the two functions we already win. Wiring them raises a factor that is already the largest. Later, not never |
| "add a trained model" | — | `REJECTED_UNMEASURED`: no local arm can price it |

### Step 3 — Simplify

**One new part, and it is a key, not an engine:**

> **The edit site is the key.** The store today keys the *program* (`memory_exact 0.0481`). The
> recurrence measurement says the *shape plus one context line on both sides* recurs at `0.1584` and
> that a recurrence replays exactly `0.3039` of the time. A key is not a new engine; it is a change to
> what an existing engine indexes on. Everything else in the plan is a wiring change to a module that
> already exists and already has a receipt.

If a second part is needed, it is **the intake** — one question, `log₂(class)` bits, asked after the
world is exhausted. It is a dialogue, not a model.

### Step 4 — Accelerate

Speed is not a virtue here; it is the **mechanism** by which `p → 1` becomes affordable, and `p → 1` is
the only way `C·R·S` clears a frontier bar (§5.2). The measured budgets:

| operation | ours | the frontier's equivalent |
|---|---|---|
| recall a verified lesson | **0.3 ms** (learn 55.3 ms once) | 30–45 s per self-edit evaluation (SEAL); 16.8 min to fit one per-document adapter (microfitting) |
| the machine describes its own repertoire | **47 s** for 4,621 options, 0 bytes stored | a retrained model |
| index the whole tree | **0.4 s** for 3,049 modules | — |
| one potted fact | **94 µs** aggregate, **8 µs** query at 206 facts | a retrieval hop plus a model call |
| one verified task | **$0.00** | `$6.88–$14.30` on Terminal-Bench 4.1 |

We are between **10⁴ and 10⁵** faster per checked step, and `0.2978^k` collapses because `k` independent unverified
decisions multiply. `0.95^10 = 0.60`. `0.99^10 = 0.90`. The whole design is therefore: **spend the
latency advantage on checking every step, not on searching more** — because a check at 0.3 ms is free
and a check at $0.02 is not.

### Step 5 — Automate

The flywheel is already built and already measured to be worthless *as wired*: **the skill store's
contribution to repair is identical to an empty store** (ablation, `AUTONOMOUS_CAUSAL_SWE…_V2`). That is
the single most important sentence in this document, and it is not a reason to build a new flywheel. It
is the instruction for what to automate: **key the lesson on the site, and let retirement be automatic**
(`rule_expiry_v1` already exists and already fails closed). Automate the *ratchet*, not the library.

---

## 5. The pre-action math: measured before a line was written

Full payload: `canonical/verification/FRONTIER_PARITY_GATE_20261201_V1.json`. Reproduce:
`python3 canonical/tools/frontier_parity_gate_v1.py`.

### 5.1 The gate reproduces a number it did not produce

`C·R·S = 0.558 × 0.1938 × 0.280 = 0.0303`, against a measured end-to-end `0.0433`. Ratio `0.70`.
Declared tolerance before the run: `0.5×–2.0×`. **Status `REPRODUCED`.** The product is not a story
about the pipeline; it is the pipeline, within 30 %. (Phase 11 had no such check, which is why it could
report `7/7` on the same day as `0/10`.)

### 5.2 The binding constraint is not the one everybody is working on

In a product, every elasticity is one, so the factor that runs out of headroom first is the only one
worth spending on:

| factor | current | ceiling (with a named experiment) | headroom |
|---|---|---|---|
| **C** | 0.558 | 0.95 | **×1.70 — binding** |
| S | 0.280 | 0.98 | ×3.50 |
| R | 0.194 | 0.85 | ×4.39 |

**Coverage binds.** No proposal engine, however good, can multiply past `0.95 × 0.85 × 0.98 = 0.791`.
Every round in this repository's recent history has worked on R (new synthesis engines) while C sat at
`0.558` with a hard cap. That is the single largest misallocation the arithmetic can see.

### 5.3 The minimal plan, solved rather than chosen

For each subset of factors, hold the rest at *current* and let the members rise to their ceilings. The
smallest subset that can reach the target is the plan. For **SWE-bench Pro public (`0.615`)**:

| subset | reachable? |
|---|---|
| any single factor | no — the best is `0.95 × 0.1938 × 0.28 = 0.052` |
| any pair | no — the best is `0.558 × 0.85 × 0.98 = 0.465` |
| **all three** | **yes** → required `C 0.95, R 0.669, S 0.967` (worst case **×3.45**) |

So the plan is not "one thing". It is **three things, none deletable, each with a named experiment** —
which is the opposite of adding a model and *also* the opposite of a single silver bullet. And the
allocation is not a preference: it says spend on S ×3.5 and R ×3.45 and push C to its cap ×1.70, in that
order of cheapness.

### 5.4 The gate rejects the plan its author preferred

| plan | product | verdict |
|---|---|---|
| `P0` current wiring | 0.0303 | below |
| `P1` run the whole module on every candidate (S → 0.90) | 0.0973 | below — **×3.2 for one wiring change** |
| `P2` + corpus query for the ask (C → 0.80) | 0.1395 | below |
| `P3` + store recall raised (C 0.80, R 0.85, S 0.90) | **0.6120** | **REJECTED — short by 0.5 %** |
| `P5` reallocated by the solver (C 0.95, R 0.67, S 0.97) | **0.6174** | `ON_CREDIT` — clears, but every factor is a projection |
| `P4` add a trained model | — | `REJECTED_UNMEASURED` |

`P3` is the plan I would have written by hand. It spends on R (0.85) when R needs `0.669`, and
under-spends on C, which is capped. **The gate rejected it and the solver produced the allocation that
clears.** That is the loop the last message demanded, executed once, with a number.

### 5.5 Where the frontier is weak is where we are strong — and it is measurable

| benchmark | target | factors that must move | worst multiplier | honest reading |
|---|---|---|---|---|
| **OSWorld 2.0** (binary completion) | **0.206** | C, R | ×4.00 | **S may stay at 0.28** — the only bar reachable without fixing admission |
| SWE-bench Pro public | 0.615 | C, R, S | ×3.45 | clears at 0.617 with zero margin |
| Terminal-Bench 4.1 | 0.712 | C, R, S | ×3.95 | needs S at its 0.98 ceiling |
| SWE-bench Verified | 0.768 | C, R, S | ×4.26 | needs **every** factor at its ceiling — no slack anywhere |

The frontier's own paper says why the first row is the hole: on 108 long workflows the best agent
completes **20.6 %**, and the authors state the missing piece is not a bigger model but that agents
"cannot hold a task-level model together over a long horizon" and spend **under 7 % of their budget
repairing their own errors**. Our design is a state machine whose every step is executed and checked,
with `0.3 ms` recall. **The frontier is weakest exactly where a check is expensive for the frontier and
free for us.** That is not a coincidence to exploit rhetorically; it is the one place the arithmetic and
the vendor's own paper agree.

> Caveat, stated because it is a constraint and not a detail: OSWorld needs a display and a container.
> Neither is in this sandbox. The gate can price that plan; this machine cannot run it.

---

## 6. The instant-learning breakthrough, and the three ways we are not using it

The user is right that it is underused, and wrong about why. The reason is not that we have not
generalised it far enough. It is that its output is currently **unaddressable**: the store contributes
**nothing** to repair (ablation, identical to an empty store), and its exact recall is **0.0481**.

Given that, three consequences are sitting unused, and each is arithmetic rather than opinion:

### 6.1 A monotone system's score is order-dependent — and nobody measures it

A stateless system has `P(task k) = θ` for every `k`. A monotone one has `P(task k) = f(tasks 1..k−1)`,
with `f` rising — the recurrence curve already rises by quarter: `[0.149, 0.288, 0.273, 0.394]`. So the
correct report is not a scalar, it is **a curve**, and the correct metric is `dP/dTask`. No frontier
vendor publishes it, because they cannot have it. Reporting a curve instead of a scalar is a capability
axis we win by construction, and it costs nothing to measure — it is the same run, read per task
instead of in aggregate. It is also legal only one way: **the curve and the task order must be
published together**, so that a reader can see how much of the rise is order and how much is anything
else. A curve with a hidden order is a single number with extra steps, and that is the failure this
document exists to prevent. **This is the cheapest unexploited asset in the project.**

### 6.2 The lesson is a program, so composition is free — but only if the key is the site

`0.1584` recurrence × `0.3039` exact replay = `0.0481`. The `0.1584` is a property of *edits*, not of
us; the `0.3039` is a property of our *key*. Raising the second term is a keying change (§4 step 3).
Raising the first is impossible — and that is the real finding: **instant learning can never serve more
than the fraction of real edits that recur**, and multi-line edits recur at `0.1124`. So the honest
target is not "learn everything once"; it is **`C × 0.1584` of the work, delivered at 0.3 ms**, which is
still `10⁴×` cheaper than the frontier's route to the same fraction.

### 6.3 JIT knowledge means the knowledge is compiled at use time — including the *repo*

The repertoire round proved a machine can describe itself in 47 s and store nothing. Generalise it: the
same instrument, pointed at the task's own tree, is the F1 substitute, and the census already runs it:
**3,049 modules in 0.4 s**. A prior is a compression of *somebody else's* repository; the query is a
compression of *this* one, which is also the one the answer is in.

---

## 7. What the frontier actually does — read, not assumed

Read on 2026-12-01; none of it run by us; dates are the pages' own.

| finding | number | why it matters here |
|---|---|---|
| **AlphaEvolve / FunSearch**: LLM proposes, evaluator decides, population remembers. Announcement May 2025; 48 multiplications for 4×4 complex matrices; 0.7 % of Google's fleet compute recovered; ~75 % of 50+ open problems matched, ~20 % improved | arXiv 2506.13131; Tao et al. arXiv 2511.02864 | the frontier's best systems are **our architecture plus a mutation operator**. "The evaluator is the system." We own the evaluator |
| **Agentless**: fixed localise → repair → validate, no agent loop | **32.0 %** SWE-bench Lite at **`$0.70`**/task; 38.8 % Verified; localisation alone puts the GT file in the set **78–81 %** | adding autonomy is not the lever; **selection** is — consistent with `S = 0.28` being our worst factor |
| Agentless's own benchmark audit | ~**19 %** of SWE-bench Lite issues flawed (fix in the description, or missing info) | a benchmark is a thermometer. It also means the frontier's headline is partly the benchmark's |
| **FlashFill / PROSE**: version-space algebra, no neural net | correct from **one example 74 %** of the time, `<1 s`, shipped in Excel 2013, hundreds of millions of users, POPL most-influential 2021 | existence proof that instant learning without parameters is a **product**, not a research curiosity |
| **Microfitting**: one cached LoRA per document, 12.7 M params | +**38.2 %** relative; 16.8 min per document on two GPUs | the frontier's "instant learning" is `10⁴×` our cost and forgets nothing only because it never shares parameters |
| **In-Place TTT** (ICLR 2026 oral), **SEAL**, **VDS-TTT** | fast weights at inference; 30–45 s per self-edit evaluation; +32.3 % relative | the frontier is spending 30–45 s per *edit* we spend 0.3 ms per *recall* on |
| **OSWorld 2.0** (XLANG Lab, Jun 2026) | **20.6 %** binary, 54.8 % partial on 108 workflows (median 1.6 h); under **7 %** of budget on self-repair; failure is state management | the structural hole in the frontier, in the frontier's own words |
| **Library Drift** (arXiv 2605.19576), **Ratchet** (2605.22148), **The Blind Curator** (2607.07436) — recorded in this tree by `AN_ASSET_MUST_KEEP_PAYING_FOR_ITSELF_20261125` | a skill library that grows without outcome-driven retirement **drifts below** the no-skill baseline; a biased judge silently switches retirement off, "sparing only near-zero-false-pass, verifier-like graders" | we have near-zero-false-pass, verifier-like graders. **Our graders are the escape hatch the literature says almost nobody has** — and we are not cashing it in |

The pattern across all of it: **the frontier's own best results come from a small proposer in front of
a strict evaluator with a memory.** They pay `$6.88–$14.30` a task and 30–45 s a self-edit for the
proposer. We own the evaluator and the memory and pay `$0.00` and 0.3 ms. The one thing we lack is
cheap, and it is not a model when the world is attached.

---

## 8. The order of execution — six experiments, each with a kill condition

Each one is a measurement that can fail, priced in factors, ordered by the solver, and none of them is
"build an engine".

| # | experiment | measures | current → required | kill condition |
|---|---|---|---|---|
| **1** | run the **whole module** on every candidate that passes the target test, on the 25 tasks of `WHERE_THE_SWE_BENCH_LOSS_IS` | `S` | `0.28 → 0.90` (×3.2 on the whole result) | if `S` stays `< 0.45`, the 16 "never reached the module" rows were not the cause and `S` must be re-derived |
| **2** | **key the store on the edit site** (shape + one context line both sides), not the program; re-measure on the 691 sites | `store_exact_recall` | `0.0481 → ≥0.30` | if recall rises but repair does not, the store is not on the critical path and the flywheel is deleted, not tuned |
| **3** | **corpus query**: for every name a fix introduces, does it resolve inside the task's own tree at parent? | `C` (the `0.95` ceiling claim) | measure it — it is *the* unchecked assumption | if `C < 0.70`, the whole F1-substitution argument is false and a prior becomes necessary, not optional |
| **4** | **read the run per task, not in aggregate** | `dP/dTask` | first measurement, no target | if the curve is flat, instant learning contributes nothing to the score and §6.1 is withdrawn |
| **5** | **one question**: put the residual class's two sentences to the owner; measure bits bought per question | `log₂(class)` | `1` bit, `≤1` question | if the collapse costs more than `log₂(class)` questions, the residual is not a matter of words and §1.2 is wrong |
| **6** | **ablation admission**: for each module the plan touches, remove it and re-run 1–5 | the value of every part | ≥0 modules deleted | if no module can be shown to earn its place, the library is inert and the honest move is to freeze it — not to add |

Experiments 1, 2, 3 and 4 need nothing that is not already on disk. 5 needs the owner. 6 is the ratchet.

**What this plan buys, if 1–3 land:** `C·R·S = 0.617` against `0.615` — SWE-bench Pro parity **on
credit**, with `S` at `0.97` and `R` at `0.67`, on a design with **zero new engines and zero
parameters**. **What it does not buy:** SWE-bench Verified (`0.768`) needs every factor at its ceiling
with no slack, and this document does not claim it. The gap between "parity on one board" and "parity
everywhere" is the honest size of what is left, and it is stated as a number rather than as a mood.

---

## 9. What this document refuses to claim

* That any frontier number here was reproduced by us. Every one is a board read on a date, in §7.
* That `P5 = 0.6174` is a result. It is `ON_CREDIT`: three projections, three named experiments, none run.
* That the `0.2978` action law forecasts a task rate. It was measured on **one shell action**; `0.2978^k` is used here only to explain *why* speed converts to reliability, never as a forecast.
* That the `C = 0.558` / `R = 0.1938` / `S = 0.280` factors generalise beyond the 231-task run they came from. They are the best public numbers on disk, not a distribution.
* That the OSWorld plan is executable here. It prices; this sandbox cannot run a display.
* That anything in §2 is a capability because it is registered. `8 of 2,174` can prove they run; the rest are entries.

---

## 10. The one sentence, if only one survives

> **We are not short a model. We are short a key, a question, and one test run — and the arithmetic
> says those three are worth `0.612 → 0.617` against a frontier bar of `0.615`, while the model we keep
> proposing cannot even be priced.**
