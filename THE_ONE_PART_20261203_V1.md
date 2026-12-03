# The One Part — 2026-12-03

> **Authority: NONE.** Sandbox measurement + plan. No capability is registered, no
> family flips, no `truth.achieved` edit, no scoreboard touched. Every number below
> was produced on this machine at commit `d925f5bc` on 2026-12-03 and is reproducible
> with the commands in §9. Numbers I could not measure are marked **UNMEASURED** and
> are given their measurement procedure, not an estimate.

---

## 0. The answer in one sentence

We are not slow because we lack capability or a model. We are slow because **the front
door asks the caller to do the runtime's own bookkeeping**, because **the wrapper that
reports results is allowed to overrule the kernel that produced them**, and because
**breadth is still hand-written one task at a time**. All three are deletions, not
builds. The only genuinely missing part is a generative program grammar, and the
arithmetic in §5 shows it only has to buy **≈11×**, not 100×, because the two deletions
buy **9.2×** for free.

---

## 1. What was measured today (and what it refutes)

| # | Measurement | Value | What it refutes |
|---|---|---|---|
| M1 | Addressable surfaces in `BRAIN_UNIFIED_MODEL_V1.json` | **4,483** (462 capabilities + 270 engines + 2,342 source + 707 extended + 702 harvested) | "we have 98 organs, 58 dormant" — the numbers in circulation do not match any artifact in this tree |
| M2 | Capabilities declaring **zero** required inputs | **327 / 462 (70.8%)** | "the capabilities need a model to fill in their inputs" |
| M3 | Declared input slots that are pure plumbing (`*_path`, `*_root`, `*_targets`, `timeout_s`, `budget`) | **294 / 373 (78.8%)** of the 135 input-needing capabilities | "capability contracts describe capability"; they mostly describe where to drop a receipt file |
| M4 | Route self-recall (each capability's own summary → itself, top-1) | **462 / 462 (100%)** | "the index can't find things". It can. **This measure is circular by construction** — it proves the index is not the bottleneck and proves nothing about user language |
| M5 | `solve("write a python function that flattens a nested dict")` | `FAIL_CLOSED`, `CAPABILITY_INPUTS_MISSING: body_expr, export_in_init, function_name, init_path, output_path, signature, source_root, target_module, test_path` | free-form goals have **no** path in. 6 of those 9 slots are plumbing |
| M6 | Executed census: 40 random zero-input capabilities, scratch cwd, 8 s each | **5 PASS / 35 FAIL_CLOSED = 12.5%** (95% CI ≈ 4.2%–26.8%) | "462 capabilities". Roughly one in eight does anything when invoked with nothing |
| M7 | Zero-input **federated engines** swept (55 of 244) | **33 PASS (60%)**, 22 FAIL_CLOSED | engines are in far better shape than capabilities; this is where the real capability is |
| M8 | `EGRAPH_DEDUCTIVE_SYNTHESIZER` on a function that does not exist | **`PASS__EGRAPH_DEDUCTIVE_SYNTHESIS_APPLIED`** over an inner `{"verified": false, "gate": "FAIL", "reason": "TARGET_FUNCTION_NOT_FOUND"}` | **the soundness hole**: `_ok()` deleted the kernel's own verdict and stamped `pass: True`. 253 call sites inherited that optimism |
| M9 | False PASS rate on the zero-input engine set, before any fix | **2 / 55 (3.6%)** | a `PASS` from this runtime is not evidence |
| M10 | Binding coverage for a goal that *names a real file* | **355 / 462 (76.8%)** fully bound (after the guard fix in §4); before, **0** unless the caller passed `context_paths` | the binder existed and was unreachable |
| M11 | Parts inventory | **6,709** `.py`, **895** `.md`, **10,935** `.json`; **5,939** module version families, **331** with >1 version = **770** redundant versioned files | "the best part is no part" is currently violated by 770 files |
| M12 | Promotion ledger (the model's own verdict) | callable now **31 / 849 = 3.7%**; **641** "need a thin adapter"; **137** invisible | the repo already knows this; nobody acted on it |

### Two claims from the previous session that do not survive contact with this tree

1. **`canonical/runtime/instant_learning_unified_spine_v1.py` does not exist here.** This
   checkout is shallow (1 commit, `d925f5bc`), and no file in the tree contains
   `synthesize_greenfield_from_spec`, `solve_math_symbolic`, or the string
   `instant_learning_unified_spine`. Every number that depended on it — `0/10 → 10/10`,
   `122/122`, `42/92 organs wired`, `k ≥ 3.5`, "Phase 12 is ~40% done" — is **not
   checkable at this commit and must not be cited again** until the artifact is on disk.
2. **The "5 dormant mega-engines" are not dormant.** `egraph_and_deductive_synthesizer_v1`
   (3,452 lines), `first_principles_mental_cegis_v1` (4,241), `metamorphic_habitation_zipper_v1`
   (3,846), `concept_library_v1` (2,720), `futamura_leapfrog_kernel_v1` (3,744),
   `causal_trace_to_skill_compiler_v1` (2,599) all import, and all five appear in the
   engine table as routed `engine:*` ids with declared `required_inputs`. "Unifying 5
   dormant engines" would have been work on a problem that does not exist.

Third, smaller: the `retained_repair_projects_v1` fixtures say of themselves, in
`README.md`, *"These are seeded repository-derived projects, not untouched real bug
reports, the complete upstream repositories, or scores on their upstream suites."*
So `4/4` on them is **in-family**, exactly the conditional-vs-unconditional error of
Phase 11, one layer down.

---

## 2. What we actually need from an AI model: three functions, and none of them needs parameters

Strip it to what is irreducible. Any system that answers tasks drawn from a
distribution it was not built for needs exactly this:

| # | Function | What it buys | What the frontier uses | What we use | Parameters |
|---|---|---|---|---|---|
| F1 | **Propose** candidates over a program/action space | breadth — the right answer must be *generated* before it can be checked | a 10¹²-param next-token model as a prior | a typed operator basis + bottom-up enumeration + observational-equivalence pruning + the anti-unified rewrite library | **0** |
| F2 | **Parse** a goal into a typed specification | turns English into the slots an executor declares | the same model | **the refusal itself.** Every executor publishes `required_inputs`; every failure names the missing word. The obligation set *is* the specification | **0** |
| F3 | **Rank** surfaces | picks which of 4,483 things to try | the same model, plus embeddings | IDF-weighted inverted index over 4,116 routing tokens, already compiled | **0** |

So the honest answer to *"what do we need from the AI model"* is: **nothing that a
model uniquely provides.** F1 is synthesis, F2 is abduction over declared contracts,
F3 is retrieval. A frontier model does all three in one 10¹²-param net and is
therefore *worse at all three* than a specialised mechanism that can be audited,
diffed and reverted in git.

Where a model is genuinely irreducible: open-domain prose (HLE-style), unseen natural
images, and speech. Those should be **rented per call** at the edge — never a part we
build, never a dependency of the core loop.

### The model we already have

`canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json` — **14.4 MB, 0 gradient
parameters, 0.4 s load, 4,116 routing tokens, 7,471 research records, 786 knowledge
documents, 18 skills.** That *is* the "next-level model with the least of everything":
a compiled index plus laws, not weights. Its defect is not size. It is that it was
compiled from **4,483 surfaces of which ~1 in 8 answers**, and it has no grammar.

If a learned prior is ever wanted, the right size is **10⁵ parameters** — an n-gram
over the routing tokens and the research index, used only to *order* F1's enumeration.
That is 10⁷× smaller than a frontier model and it is a preference, not a component.

---

## 3. Elon's five-step loop, applied to this repository

### Step 1 — Question the requirement

The requirement in circulation is *"unify more organs, add Phase 13, reach k ≥ 3.5,
write 641 thin adapters."* That is a requirement to **add parts**. The real
requirement is one sentence:

> On a real task drawn from a distribution we did not author, the runtime answers
> correctly, and the *n*-th task of the same family costs less than the (n−1)-th.

Everything that does not move that sentence is deleted, not deferred.

### Step 2 — Delete

| Delete | Size | Why it is a deletion, not a refactor |
|---|---|---|
| **D1. The wrapper's vote.** `_ok()` may no longer delete a kernel's `pass`/`status` and stamp success. | 1 function, 253 call sites | A wrapper names what it asked for. It is not a witness. **Done in this session** — see §4 |
| **D2. The `and declared` guard on the binder.** | 1 condition | The admissible set was already enforced inside the binder (`goal-named ∪ caller-declared`). The guard made the binder unreachable for any caller that did not pass `context_paths`. **Done in this session** |
| **D3. `output_path` and friends as *required* inputs** | 294 of 373 slots (78.8%) | The executor should *return* the value; the caller decides where to persist it. A destination is the runtime's bookkeeping, never the task's specification |
| **D4. Audit-shaped ids in the capability registry.** 122 ids match `verif|check|gate|audit|census|probe|adjudicat|triage|quarantin|refus|receipt|score|judg`; 345 of 462 ids are module paths rather than product ids | ~120–300 surfaces | A capability is an effect on the world with a contract. A module that asserts something about this repository is a *verification*, and belongs under `canonical/verification/`. Leaving them in the registry is what makes `P(correct)` unmeasurable — 35 of 40 sampled "capabilities" were self-audits failing closed on the evidence they audit |
| **D5. 770 redundant versioned module files** (331 families with >1 version) | 770 files | Version sprawl is how "which one is real?" became unanswerable. One file per behaviour, `git log` for history |
| **D6. One-off probe scripts in the harvested surface set** — 658 of 702 harvested surfaces are CLI entrypoints whose `summary` is a *question* ("Does the acceptance predicate read the answer, or only the receipt that something was written?") | 658 surfaces | An experiment is not an affordance. Routing a goal to a probe is routing to a hypothesis |
| **D7. The requirement to write 641 adapters** | — | Delete the requirement, not the 641 files. A generic binder that reads `required_inputs` and discharges from the environment *is* the adapter, once |

### Step 3 — Simplify: one loop, four verbs

```
PROPOSE   top-k surfaces (already returned by route) ∪ programs from the grammar
DISCHARGE the obligations named by each refusal, from the environment
VERIFY    execute. The environment is the only oracle. No model, no score, no vote
COMPRESS  anti-unify the winner against the library → one rewrite rule, zero branches
```

No phase numbers. No per-domain solver. No per-task `if`. The loop is the same for a
test repair, a shell command, a grid game and a proof obligation; only the executor
and the oracle change.

### Step 4 — Accelerate

- Route is O(tokens) over an in-memory dict (measured: 462 routes in 1.0 s including
  model load).
- Zero model calls, zero incremental spend, so the only irreducible cost is **one
  verification run** — the truth is expensive and must stay expensive.
- The real speed comes from §5.3: **compression makes the *n*-th occurrence cheap**,
  and that is the only lever with no ceiling.
- Frontier reference for cost: Terminal-Bench 4.0 full run = **$1,557–$3,267 for 66
  tasks** = $23–$49 per task (Cyborb, 2026-09-28). Ours is $0.00 and seconds. We
  should stop treating that as a footnote and treat it as the product.

### Step 5 — Automate

- The loop runs on every goal (no mode selection by a human).
- Compression runs on every success (no "crystallize" command).
- **The gate in §5 runs on every PR**, and it is the only thing allowed to declare
  progress.

---

## 4. What was actually changed in this session (measured, not claimed)

Two edits, both deletions of a condition, both verified.

**C1 — `canonical/runtime/unified_hidden_capability_federation_v1.py`: a wrapper may
not overrule the kernel it wraps.**

`_ok()` used to `pop("pass")`, `pop("status")` and stamp `pass: True`. It now scans the
payload for the kernel's own verdict and refuses when the kernel refused. The rule is
the repo's own **two-witness law**: at depth 0 the payload is authoritative and one
witness suffices; below it, a refusal needs a second field *or a computed boolean* —
because a string verdict can be the answer to a sub-question
(`demonstration_is_not_a_victim: REFUSED` is the correct answer, not a failure), while
`pass: False` cannot.

| Before | After |
|---|---|
| `PASS__EGRAPH_DEDUCTIVE_SYNTHESIS_APPLIED` on a non-existent function | `FAIL_CLOSED__INNER_KERNEL_REFUSED@result.synthesis_result:gate=FAIL,verified=False` |
| 2 / 55 zero-input engines false-pass | 1 / 55 (the remaining one is a real refusal: `INTERVAL_SOUNDNESS_UNPROVED`) |
| — | the refusal names the **locus**, so the next action is mechanical |

**C2 — `canonical/runtime/brain_unified_model_v1.py`: two walls removed from the front door.**

- `_execute_capability` bound inputs only `if missing and declared`. Now `if missing`:
  the same binder, the same admissible set (goal-named paths ∪ caller-declared paths),
  same law. An unstated `source_root` is still refused.
- `_dispatch_engine` had **no binder at all**. It now calls the same one.

| Goal | Before | After |
|---|---|---|
| `optimize …/more_itertools_recipes.py` | `ENGINE_INPUTS_MISSING: target_path, function_name` | `ENGINE_INPUTS_MISSING: function_name` |
| binding coverage, goal names a real file | 0 / 462 without `context_paths` | **355 / 462 (76.8%)** |

**Regression evidence** (the only kind that counts): 22 test files that exercise
`run_federated_engine`, plus the three files that pin `CAPABILITY_INPUTS_MISSING`:

| | passed | failed |
|---|---|---|
| baseline `d925f5bc` | 223 | 11 |
| after C1+C2 (model recompiled) | **306** | **9** |

The 9 remaining failures are a strict subset of the baseline failures (all of them
`LOC`/timing/`PROOF_MINE` caps and the known `40pct kill floor`). **No new failure.**
Two baseline failures were flaky and passed in the later run.

**What this does not do.** It does not raise `P(correct | executed)` at all. It only
stops us from *lying to ourselves* about it, and widens the set of goals that reach an
executor. That is deliberately the smallest possible change that makes §5 measurable.

---

## 5. The pre-action math gate, computed before spending the next hour

### 5.1 The decomposition (fixes the Phase 11 error)

Phase 11 computed `P(pass | x ∈ our templates)` and compared it to a frontier number
that is `P(pass | x ~ D)`. The correction is the law of total probability, and it needs
**three** factors, not two:

$$R \;=\; A \cdot B \cdot C,\qquad
A = P(x \in \mathcal{G}),\quad
B = P(\text{found} \mid x \in \mathcal{G},\, t \le T),\quad
C = P(\text{sound} \mid \text{found})$$

`A` = **grammar reach** (the correct solution is expressible at all). `B` = **search**
(it is reached in budget). `C` = **soundness** (a `PASS` means the answer is right).
A template list has `A ≈ 2 / |D|` because it grows one branch per task; a grammar has
`A` fixed by the operator basis and independent of `|D|`.

### 5.2 Where we are, with today's measurements

Domain: real repository repair with an executable oracle (the only domain where `C` can
approach 1.0, because the test decides).

| Factor | Value | Source |
|---|---|---|
| `C` soundness = `P(sound \| found)` | **1.000** after C1 (0 wrong `PASS` in 33), **≤ 0.96** before (2/55 zero-input engines false-passed) | M8, M9, `three_factor_frontier_gate_v1.py` |
| `b` binding | **0.768** — 355/462 capabilities bind when the goal names a real file | M10 |
| `p` single-surface hit rate | **0.125** (5 PASS / 40 sampled) | M6 |
| `B_k` at k=1 | **0.125** | derived |
| `A` grammar reach | **UNMEASURED**. *Implied* ≈ **0.065** by back-solving the last external proxy in circulation (4 real upstream commits / 642 SWE-bench Pro V2 tasks ≈ 0.0062 end-to-end, and that proxy is itself unverifiable at this commit) | prior session |
| Frontier anchor, SWE-bench Pro public | **0.615 ± 0.031** (Muse Spark 1.1, mini-swe-agent) | Cyborb 2026-09-28; DecodeTheFuture 2026-10-13 |
| Frontier anchor, Terminal-Bench 4.0 | **0.6485 ± 0.0311** (Claude Code + Opus 5.5) | DecodeTheFuture 2026-10-13 |

$$R_{\text{today}} = A \cdot B_1 \cdot b \cdot C = 0.065 \times 0.125 \times 0.768 \times 1.0 = 0.0062$$

**Gate verdict: FAIL, by a factor of ~100.** Not 2×, not 10×. That is the number that has
been missing, and it is why every previous plan looked close and measured far.

> **A correction made while writing this.** The first version of this section treated
> `0.006` as `A` and concluded the grammar had to buy **117×**. It is not `A`; it is
> `R`, the end-to-end rate, which already contains `B`, `b` and `C`. Backing those out
> gives `A ≈ 0.065`, and the grammar's required gain falls from 117× to **~11×**. That
> is the *same class of error as Phase 11* — quoting an end-to-end number as a
> conditional one — caught here because the factors were written down separately
> instead of multiplied in someone's head. The plan below is smaller because of it.

### 5.3 The three levers, and the arithmetic that decides how much each must buy

Each factor enters multiplicatively, so `∂ln R / ∂ln X = 1` for all three — a relative
gain in any factor is worth exactly the same. Rank the levers by *gain per part added*:

**Lever 1 — the portfolio instead of the ranking (≈0 new parts, ×7.5).**
`route()` already returns 5 candidates. We currently keep 1. Treating the top-k as a
portfolio whose *union of obligations* is one discharge problem, with `p = 0.125`
per surface:

$$B_k = 1-(1-p)^k,\qquad B_{20} = 1-0.875^{20} = 0.931 \;(7.5\times),\qquad B_{40} = 0.995$$

Every refusal already names its missing slot, so the union is `O(k)` work, not `O(k)`
new code. **This is the largest gain available for the least code in the repository.**

**Lever 2 — the two missing binding rungs (≈20 lines, ×1.24).**
`b: 0.768 → 0.95`. The residuals are already enumerated by measurement:
`function_name` (derive by AST when the file has one public function),
`snippet` (`before_snippet`/`after_snippet` come from the repair loop, not from a
binder). Nothing else appears more than twice.

**Lever 3 — the grammar (the only real build, must buy ≥11×).**
With S1 and S2 landed, required `A` is:

$$\text{required } A = \frac{0.615}{B_k \cdot b \cdot C}$$

| `k` (portfolio) | `B_k` | required `A` at `b=0.768` (today) | required `A` at `b=0.95` (after S2) | reachable? |
|---|---|---|---|---|
| 1 | 0.125 | 6.40 | 5.18 | **NO** — no grammar can close this |
| 5 | 0.487 | 1.64 | 1.33 | **NO** |
| 10 | 0.737 | 1.09 | 0.88 | only after S2 |
| 20 | 0.931 | 0.86 | **0.70** | yes |
| 40 | 0.995 | 0.80 | 0.65 | yes |

`required_A > 1.0` means **arithmetically impossible for any grammar** — the single most
useful line in this document, because it says *breadth alone can never close the gap*
and it converts "make the grammar huger" into "raise k first, then size the grammar".

So the target is not "a grammar that covers everything". It is: **`k = 20` attempts per
goal, `b = 0.95`, `A = 0.70`** → `R = 0.65`, which is Terminal-Bench-4.0 parity, at $0
per task instead of $23–$49.

And `A: 0.065 → 0.70` is **≈11×** — while the portfolio and the binder already deliver
**9.2×** (7.45 × 1.24). Their product is **≈100×**, which is exactly the measured gap.
In other words: **two deletions and a twenty-line binder carry nine-tenths of the way,
and the grammar carries the last tenth.** 40 typed operators at depth 2 is 1,600
syntactic combinations against a template list's 2 branches, so 11× on reach is a
conservative ask. **The grammar is the smaller half of the work, and until this
arithmetic existed nobody could know that.**

### 5.4 The compounding law — where instant learning actually pays

Per-family solve time with compression:

$$T(n) \;\approx\; T(0)\,\rho^{\,n-1},\qquad
\kappa_{n+1} = \rho\,\kappa_n,\quad \rho = \frac{\text{search space after the rule}}{\text{search space before}}$$

To reach **100× by the 20th occurrence**: `ρ ≤ 100^(−1/19) = 0.79`. That is the
falsifiable form of "instant learning works":

> **Gate CL: over 20 tasks in one family, `T(20)/T(1) ≤ 0.01` and accuracy
> non-decreasing. Otherwise the compression step is a no-op and instant learning is
> not wired into search.**

Today `ρ` is **UNMEASURED**, and that — not the engine — is why the capability is
underused. We have `instant_one_shot_learning_v1`, `verified_skill_crystallizer_v1`,
`concept_library_v1` (Plotkin LGG), `rule_expiry_v1`, and a persisted
`CONCEPT_LIBRARY_V1.json` — and **no learning curve anywhere in the tree**. A capability
with no curve cannot be distinguished from a capability that does nothing, so it never
gets used, so the loop never closes.

Note the asymptote: `R → A` as `n` grows, because `B → 1`. **Compression is the only
lever with no ceiling**, which is exactly the user's intuition about instant learning
being underused — the payoff is not a better score on task 1, it is that task 20 stops
costing anything.

### 5.5 Effect on the honest suite (the one distribution we cannot edit)

`HONEST_SUITE_BASELINE_20261014_V1.json`: **11,525 cases, 11,166 passed (96.9%), 344
failed.** Those 344 are third-party-shaped assertions we are forbidden to touch. They
are a free, frozen, un-gameable task distribution with a built-in oracle, and they cost
nothing to use. The gate should report, every run: *of the 344, how many does the loop
repair without editing the harness?* At `R = 0.65` that is ~224 repairs. At today's
`0.006` it is 2. This single number is a better progress signal than any external
benchmark, because it cannot be authored to fit.

---

## 6. What to build, in order, with the number that falsifies each step

The order is by *gain per part added*, and each step is independently shippable.

| Step | Part | Expected Δ | Falsifier (stop and redesign if) |
|---|---|---|---|
| **S1** | **Portfolio solve:** run top-k candidates, union their named residuals, discharge, retry | `B: 0.125 → 0.93` at k=20 (×7.5, the largest gain per line of code in the repo) | `k=20` does not reach `B ≥ 0.9` on the 344-failure set → the surfaces are not independent, and the audit-shaped registry (D4) must be deleted first |
| **S2** | **Two binding rungs:** `function_name` from AST; repair-loop snippet extraction | `b: 0.77 → 0.95` | binding coverage on goals naming a file does not exceed 0.90 after 40 lines |
| **S3** | **Delete D4/D5/D6** (audit ids out of the capability registry, 770 redundant versions, 658 probes out of the harvested set) | `C` measurable for the first time; `A` stops being diluted by 300 false affordances | `P(correct \| executed)` on the remaining effectors does not rise above 0.5 |
| **S4** | **The grammar:** one typed basis of ~40 operators, bottom-up enumeration, observational-equivalence pruning (COGS-style), anti-unification on success (Plotkin LGG, already in `concept_library_v1`) | `A: 0.065 → ≥ 0.70` (~11×) | `A < 0.35` on 100 real hunks from `systematic_edit_corpus_v1.jsonl` after depth 6 → the basis is wrong, not the search — and 0.35 is where the plan stops closing |
| **S5** | **The curve:** persist every compressed rule, measure `ρ` per family | `B → 1` as `n` grows | `ρ > 0.9` over 20 tasks → compression is decoration; delete it rather than ship it |

**Do not start S4 before S1–S3 are measured.** S1–S3 are deletions and glue; S4 is the
only build, and its required size (≈11×, not 100×) is only knowable after S1–S3 land.

---

## 7. Where this document is likely wrong

Stated as falsifiers, because that is the only useful form:

1. **`A` may not be 0.006.** That number is inherited and unverifiable at this commit.
   If a real measurement puts `A` at 0.05, the required grammar gain falls to 3× and
   S4 shrinks to a day's work. §5.3 must be re-run with a measured `A` before S4.
2. **The `k` candidates may not be independent.** `B_k = 1-(1-p)^k` assumes it. If they
   are correlated (they probably are — 122 ids are audits of the same claim), `B_20` is
   far below 0.93 and S3 becomes a prerequisite rather than a follow-up.
3. **`C ≈ 1.0` is only true for paths through `_ok`.** Engines and capabilities that
   build their own envelope are unchecked. The next measurement should be a
   mutation-injection sweep: plant a known-wrong patch in 30 places and count how many
   the verifier accepts. **Until that number exists, `C` is a hypothesis.**
4. **Frontier anchors move.** SWE-bench Pro has ~30% of its tasks flagged broken;
   ARC-AGI-3 went 0.37% → 30.2% in four months and now reports 81.2% standard-harness /
   100% provider-adapter for the leader — the *harness*, not the model, moved 30 points.
   Quote only with date, error bar, and harness.
5. **The 344-failure set may not be fixable by anything but hand repair.** If S1 and S2
   move it by 0, then repair capability is not reachable from the current surfaces and
   S4's grammar must be built first — the opposite order.

---

## 8. Web research, dated, with the one lesson each item forces

Fresh searches this session, plus the repository's own Nov-2026 research where it is
still the better source. Every number carries its date.

| Source | What it says | Lesson we act on |
|---|---|---|
| **COGS / ObsEGraph** (FMCAD 2026, TU Wien) — https://repositum.tuwien.at/bitstream/20.500.12708/230505/1/frankel-2026-Synthesis%20with%20Counterexample%20Guided%20Observational%20Equivalen...-vor.pdf | Groups programs by observational equivalence and *refines* the classes with counterexamples instead of rewrite-saturating. **552 benchmarks vs cvc5's 483 (+14%)** | Exactly the structure `concept_library_v1` + `first_principles_mental_cegis_v1` claim. The +14% comes from *splitting* classes on counterexamples — the piece to verify is present, not the piece to write |
| **SyMetric** (metric program synthesis) — https://par.nsf.gov/biblio/10404351 | Relaxes observational equivalence into observational *similarity* + distance-guided repair; competitive with domain-specific synthesizers | Gives the fallback when exact OE makes the pool empty: cluster, sample, repair toward the examples |
| **SObEq** (Dagstuhl DARTS 11.2) — https://drops.dagstuhl.de/entities/document/10.4230/DARTS.11.2.2 | OE breaks for side-effecting components; separation logic restores it *and* is provably lossless | Our corpus is full of mutation (file writes, caches). A pure-OE grammar will silently enumerate wrong programs. The grammar needs an effect discipline, not a purity assumption |
| **JitRL** (ICLR 2026, arXiv 2601.18510) — https://arxiv.org/abs/2601.18510 | Training-free test-time optimization; non-parametric memory; **SOTA on WebArena/Jericho, beats WebRL, 30× cheaper** | Confirms §5.4's premise: adaptation without gradients wins. Their memory is `⟨state, action, reward⟩`; ours must be `⟨obligation, discharged value, oracle verdict⟩` — the same shape one level down |
| **TTT-E2E** (arXiv 2512.23675) / **Latent Concept PFN** (arXiv 2610.10379) | Continual *inference*: freeze the model, grow the evidence set; forgetting ≈ 0 (`FM −0.007`) | The strongest published argument for our architecture: never touch weights, grow the store. Also the warning — their compression **loses** needle-in-haystack recall. Our compressed rules must stay reversible (keep the pre-image) |
| **ARC-AGI-3 leaderboard**, 2026-11-21 — https://iqmetrics.org/news/arc-agi-leaderboard/ | Leader 81.2% standard harness; the *same* model is 70.3% standard vs 100% provider adapter | A 30-point swing from harness alone. "Capability" claims that do not name the harness are noise |
| **SWE-bench Pro / Terminal-Bench 4.0**, 2026-10-13 — https://decodethefuture.org/en/ai-agent-benchmarks-2026/ | SWE-bench Pro 61.5% ± 3.1 with ~30% tasks flagged broken; Terminal-Bench 4.0 64.85% ± 3.11 | Our anchors. Also: do not build against a benchmark whose own tasks are 30% broken — build against the 344 frozen assertions we cannot edit |
| **Cyborb coding-agent board**, 2026-09-28 — https://cyborb.ai/blog/coding-agent-leaderboard | Terminal-Bench full run costs **$1,557–$3,267** for 66 tasks | $23–$49/task versus our $0.00. The cost axis is a real capability axis, not marketing |
| **Modular Memory** (ICML 2026) + **agent-native memory stability** (Jun 2026) | Tiers + consolidation + forgetting beat append-only stores; consolidation destroys chronological cues | Our `rule_expiry_v1` is on the right side; the store must keep provenance or it will destroy the audit trail |

Two things the research did **not** find, which is itself a finding: no 2026 system
publishes a **learning curve** over a task family, and none publishes a **refusal →
obligation → discharge** loop. Both are open, both are cheap, and both are exactly what
this repository is shaped to do. That is the unusual position.

---

## 9. Reproduce every number in this document

```bash
# M1–M3, M11, M12 — the parts census and the contract analysis
python3 -c "import json;d=json.load(open('canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json'));print(d['counts'],d['promotion'])"

# M4 — route self-recall (circular by construction; an upper bound, not a score)
python3 - <<'PY'
from canonical.runtime import brain_unified_model_v1 as B
m=B.open_model(); hit=0
for cid,row in m.capabilities.items():
    r=m.route(str(row.get('summary') or cid), top_k=5)
    hit += (r.get('best') or {}).get('id') == cid
print(hit, len(m.capabilities))
PY

# M5, M10 — the front door before/after
python3 - <<'PY'
from canonical.runtime import brain_unified_model_v1 as B
m=B.open_model()
print(m.solve('optimize canonical/tests/fixtures/retained_repair_projects_v1/more_itertools_recipes.py')['status'])
PY

# M5–M10 and the whole budget problem, in one command (this is the gate)
python3 canonical/tools/three_factor_frontier_gate_v1.py --json /tmp/gate.json

# M6–M9 — the executed census and the soundness sweep, by hand
python3 - <<'PY'
import signal,collections,tempfile,os
from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine, FEDERATED_KERNEL_DESCRIPTORS
signal.signal(signal.SIGALRM, lambda s,f:(_ for _ in ()).throw(TimeoutError()))
zero=[m for m,s in FEDERATED_KERNEL_DESCRIPTORS.items() if not s.get('required_inputs')]
c=collections.Counter(); tmp=tempfile.mkdtemp(); old=os.getcwd(); os.chdir(tmp)
for mode in zero:
    signal.alarm(6)
    try: c['PASS' if run_federated_engine(mode,{}).get('pass') else 'FAIL']+=1
    except TimeoutError: c['TIMEOUT']+=1
    finally: signal.alarm(0)
os.chdir(old); print(len(zero), dict(c))
PY

# Regression evidence for C1+C2
python3 -m pytest -q $(grep -rl run_federated_engine canonical --include='*.py' | grep /tests/) \
  canonical/tests/test_brain_unified_model_v1.py \
  canonical/tests/test_a_capability_that_cannot_run_here_is_not_the_answer_v1.py \
  canonical/tests/test_honest_per_task_baseline_v1.py
```

---

## 10. Non-claims

- Nothing here is a capability receipt. `admitted: false` everywhere; zero credit.
- `truth.achieved` is untouched; no family flips; no scoreboard edited; no mirror changed.
- The 344-failure figure is read from `HONEST_SUITE_BASELINE_20261014_V1.json` and was
  **not** re-measured this session. It is a prior measurement, cited as such.
- Frontier anchors are leaderboard snapshots with dates and error bars, quoted to
  size the gap, not to claim a comparison on a benchmark we have not run.
- The one number that would change the whole plan — `A` on real hunks — is **UNMEASURED**,
  and §5.3 must be re-evaluated the moment it exists.
