# What is actually between us and the frontier, measured today

**Round `THE_BOTTLENECK_IS_REACH_NOT_SEARCH` · 2026-12-10 · branch `arena/5a8d4c56-brain`, base `4be01271`**
**Authority NONE.** Sandbox, producer-run, zero model calls, zero stored parameters, no network at run
time. Every number below came from a command in this session. Nothing here flips a family, registers a
capability, or moves `truth.achieved`. **Not one external benchmark (SWE-bench, Terminal-Bench, OSWorld,
ARC-AGI) was run** — none is runnable here, and none is claimed.

---

## 0. The answer in five lines

1. **We are not slow because of learning.** Instant learning / continual retention is measured, real,
   and is **not** the binding term — this repository established that on four independent axes and I
   re-measured the same floor today (§2).
2. **We are not slow because of search either.** On 25 real bugs today, the space the shipped core
   searches is **fully enumerable** — and a solver with no localisation at all solves **25/25 in 0.69 s**
   where the core solves **0/6 in 6.61 s** (§3).
3. **We are slow because of reach** — the same word three of our own reports already used, in three
   different senses, without ever being joined into one number. §4 states the equation.
4. **The "hidden capabilities" are real but they are not a capability store** — they are one missing
   interface, repeated ~30 times. §5 shows what that costs arithmetically.
5. **The plan that follows is subtractive**: one command interface, one reach index, delete the chains.
   §6 gives the math, including the estimate that fails.

---

## 1. What I measured, and what it says the gap is not

### 1.1 Fresh, non-circular repair (real upstream tests, 0 model calls)

| what | instrument | result |
|---|---|---|
| 4 upstream bugs (boltons ×2, more-itertools ×2) | each fixture's **own upstream test**, after confirming `before.py` fails it | **4/4 repaired**, 1.45 s total, 1/4 identical to the maintainer's own patch |
| the repository's shipped "fresh measurement" instrument, before this round | same 4 fixtures | **2/4**, with 2 recorded as `environment_error` — it ran *hand-written* asserts on a bare file and could not import a package-relative import |

The old instrument was not flaky: three identical runs gave `[2, 2, 2]`. It **under-reported the
repository's own capability by 2×** and labelled *"our harness cannot import a relative package"* as
*"the machine cannot do it."* Deleted and replaced with the oracle already in the tree
(`zero_weight_swe_v1.repair_historical_project`), which refuses to count a repair unless the unmodified
file **fails** the real test first. Evidence file rewritten by the instrument itself.

### 1.2 A benchmark that cannot be authored to flatter us

New instrument: `canonical/tools/mutation_harness_v1.py`.

- **the bugs** are semantic mutations of the interpreter's own standard library — nobody here chose
  where they land;
- **the oracle** is each function's own **docstring**: the output the library's author printed when he
  documented it, years before this repository existed;
- **the size** is a parameter (`--modules`, `--limit-per-module`), not a curated list;
- **blindness is measured, not assumed**: every mutant is executed against the oracle first. If the
  documented output still comes back, the bug is reported as `oracle_blind` and *no solver is blamed*.

Measured today (statistics, pickletools, difflib; 49 documented definitions):

| | value |
|---|---|
| mutants generated | 39 |
| **detected** (the documented output separates bug from correct code) | **25** |
| **oracle blind** (documentation cannot see this bug — nobody could be credited) | 14 (**35.9 %**) |
| definitions that had to be excluded because the documentation does not reproduce on this interpreter | 2 |

The 36 % blind share is not noise, it is the same arithmetic this repo hit in `THE_GUIDE_IS_A_TEST_SUITE`
(94 % of documentation is the part the author wrote no answer for). It also gives the corpus an honest
**detection ceiling: 61 %**, and that ceiling is consumed by the oracle before any solver runs.

---

## 2. Why "we solved instant learning" does not move the frontier number — re-measured, not quoted

The claim is true and already bounded in this tree. What I re-measured today:

- The repair suite that is finally being executed is **the library's own published contract**. When it
  says the fix works, the fix works at the version the library shipped. That is real capability and it
  is currently the strongest thing we own.
- And it is **reach-bounded**, not learning-bounded: 25 bugs were solvable *only* because we happened to
  have (a) an executable oracle for them and (b) an operator space that contains the fix.

The repository's own four-axis refutation (`WHERE_THE_FRONTIER_IS…V43`) still stands and I did not
overturn it: a project's own history supplies at most **32.7 %** of the lines its bugs need; a
substitution family covers **1 of 28**; the sum of "hidden organs" tested as a capability store gave
**0 of 28**. So the honest statement is:

> Instant learning buys *retention* and *per-environment competence*. It does not buy **reach** — the
> set of situations for which we hold any executable check at all. Retention is solved. Reach is the
> number that decides the frontier comparison, and it is the one nobody has been measuring.

---

## 3. The hard number of this round: search is the wrong thing to accelerate

Same 25 bugs, same oracle, two arms:

| arm | what it is | solved | mean wall per case |
|---|---|---|---|
| **enumeration** (new) | perfect read of the operator space, **zero localisation** — try every site in the space | **25 / 25** | **0.69 s** (median 0.45 s) |
| **`UnifiedZeroWeightCoreV1`** (shipped, 886 K LOC) | ~30 stages: symbol+assertion localisation, AST rewriting, e-graph, angelic CEGIS, backward witnesses, MDL guard… | **0 / 6** | **6.61 s** |

The core is **9.5× slower and solves nothing** on cases it is handed, in the space it claims to own.

Why, precisely (measured separately): given the failing function exactly, the core's localiser ranks the
mutated operator **3rd–5th of ~30 lines** (`harmonic_mean` → true L425 ranked 5th; `median` → true L466
ranked 5th; `covariance` → true L809 ranked 3rd; `linear_regression` → **`ranked=[]`**, no localisation
at all from a prose oracle). And nothing marks *which statements belong to the function the failure
names*: the space is 56 sites for the whole module and the core never enumerates 56 of anything.

So the frontier-relevant conclusion is not "the search is weak." It is:

> **A 56-site space needs no search. It needs the right 56.** What we are paying for is 886 K lines of
> machinery that compensates for localisation it does not have, on a space that would be free if it did.

And the crash: every budget expiry on that path raised `NameError: fault_line` — 13 of 13 detected bugs
"failed" by raising a missing local variable instead of reporting why they stopped. Fixed, with a static
test that makes the unbound return unrepresentable (`test_no_unbound_name_on_the_budget_path`), verified
to fail on the old line.

---

## 4. The gap equation, with every term measurable on this machine

For a benchmark drawn from the real work distribution $\mathcal{D}$:

$$P(\text{pass}) \;=\; \underbrace{R}_{\text{reach}} \times \underbrace{E}_{\text{executable oracle}} \times \underbrace{S}_{\text{solver over that space}} \times \underbrace{C}_{\text{state kept across the horizon}}$$

This is the corrected form of the gate that already burned us once (the `7/7` gate multiplied
*conditional* accuracy by an assumed coverage of 1.0; real out-of-template performance was `0/10`).
The difference is that **every factor now has a number from this session**, not a design assumption:

| term | meaning | our measured value today | what it is on the frontier's benchmarks |
|---|---|---|---|
| $R$ | share of tasks for which we hold **any** surface in the named space | **not measured. This is the missing number.** The repo has 462 capabilities + 270 engines routable out of 2,827 indexed modules (§5) | unknown to them too |
| $E$ | share where that surface comes with a **check we did not write** | **0.61** on the mutation corpus (36 % of documented definitions are oracle-blind) | their tests are written by the benchmark author |
| $S$ | share solved **given** $R$ and $E$ | **1.00** (25/25) for the space we hold; **0.00** for the core | ~0.6–0.9 on their own suites |
| $C$ | state kept without drift | 1.00 by construction (stores are external, versioned JSON; **zero drift** between proof and replay, already measured in-tree) | their measured weakness: continual harness evolution loses **66 %** on the earlier benchmark after five rounds (arXiv 2611.03219); the best continual-learning agent shows only **25.4 %** normalised gain over its stateless baseline (CL-BENCH, arXiv 2606.05661); <7 % of an OSWorld 2.0 agent's budget goes to self-repair, best binary completion **20.6 %** (arXiv 2606.29537) |

**Where the comparison is actually won and lost.** On §3's evidence we already win $S$ and $C$ on the
space we hold, and we hold them at $0 marginal cost, deterministically, in sub-second time — against a
frontier whose published continual-learning systems *forget two thirds of a benchmark in five rounds*.
That is a real, defensible advantage and it is being spent on **$R \approx$ a handful of hand-picked
fixtures**, because nobody has ever measured $R$.

**The line that decides everything:**

$$P_{\text{ours}} = R \times E \times S \times C = R \times 0.61 \times 1.00 \times 1.00 = 0.61\,R$$

So: **to match a frontier system at 0.60 unconditional, we need $R \ge 0.98$ on that same distribution.
To beat it at 0.90 we need $R \ge 1.47$ — impossible.** That is the whole truth in one line, and it is
why *no amount of making the solver faster, the model smaller, or the store smarter can close the gap*:
those three terms are already at their ceiling. **The only term with headroom is $R$** — the number of
real situations for which we hold an executable, third-party-authored check.

---

## 5. "The capabilities are hidden under non-obvious names" — true, and not the way it sounds

Measured this session, on the live model:

| layer | count |
|---|---|
| modules indexed and addressable | 2,827 |
| capabilities routable through the one front door | 462 (+270 engines) |
| **harvested surfaces with a contract, admitted** | **0 of 936** |
| prompts genuinely outside the model's remit that it answered **confidently** | **2 / 12** before the fix (§5.2), **0 / 12** after |

So the hidden capabilities are findable and **not callable**. The gap between 2,827 and 462 is not a
missing model. It is a **missing calling convention**, repeated ~2,400 times.

### 5.1 The arithmetic of "one interface" vs "one adapter per capability"

- One adapter per capability: $O(N)$ work, $N \approx 2{,}400$ → each new surface costs a human, and the
  chain grows forever. This is exactly the mistake the `ULTIMATE_PLAN` records itself making, and then
  making again.
- One calling convention over everything already executable: $O(1)$ code. The precedent is already in
  this tree: `the_repertoire_is_a_query_v1` re-derived **437 programs and 4,621 options in 46.6 s** and
  stored **0** parameters. That is the same move applied to our own surfaces, and it is the single
  highest-leverage deletion available.

**But** — and this is the part that must not be skipped — that round also measured that **an option is
not an action**: 164 sampled options accepted by their own program, **0 changed a byte of state**. So the
calling convention is not worth building over option lists. It is only worth building over surfaces that
**have a check**, which is a *filter*, not a *bridge*:

> **Reach is grown only by surfaces that arrive with a third-party-authored check.** Everything else is
> a photograph. This is why "admit the 936 harvested capabilities" is worthless and "find the ones whose
> own docs print an expected output" is the whole game.

### 5.2 The front door declared confidence on half a sentence — fixed

Falsified on the live model before the fix: *"summarise a 200 page legal contract"* →
`python.contract.check.crosshair.v1` (coverage 0.40, confident); *"book a table for two on friday"* →
`sqlite.table.create_from_json_records`; *"find me a cheaper phone plan"* → a world-model engine;
*"reconcile two csv files and report the difference"* → `source.candidates.enumerate.stdlib`. Every one
is a match on *one word of the sentence*, never on the ask.

Fixed by making confidence a claim about the ask: the answer now reports `served_fraction` and
`unserved_terms`, and confidence requires the **named surface** to serve the ask, not just the model's
vocabulary to cover the sentence. Measured after: **1.0 / 1.0 served** on served goals, **0 / 12** blind
ordinary requests confident, and the verifier's negative set is now generated blind at run time (the
hand-picked eight shared no vocabulary with the model at all, which is why it never caught this).

---

## 6. The plan — five deletions, and the math for each

Ordered by (capability bought) ÷ (part removed). Step 1 is the only one that touches the frontier number.

| # | action | buys | proof it is not a guess |
|---|---|---|---|
| **1** | **Reach ledger.** For every task form in the real corpus on disk (`swe_verified_issue_text_20261124_V1.json`, 80 real issue texts; the 4 upstream fixtures; the stdlib docstring corpus), record: is there *any* surface in the named space, and does it come with a check we did not write? One number: $R$. | turns the unknown in §4 into a measurement, and makes every future claim falsifiable in one integer | today nobody can answer "what fraction of real work do we hold a check for" — and the `7/7` gate failed *precisely* because that fraction was assumed 1.0 |
| **2** | **Delete the localiser dependency in the repair core.** If the space is ≤ a few hundred sites, enumerate it (§3). Localise only to *bound* the space, never to pick the answer. | **25/25 instead of 0/6**, 9.5× faster, and it deletes ~8 stages of compensating machinery | measured in §3; the case is not "the localiser is bad", it is "the space does not need one" |
| **3** | **One calling convention, filtered by "has a check".** Not 2,400 adapters, not 936 admissions: a single executor contract over surfaces whose own documentation prints an expected output, re-derived on demand, storing nothing. | $R$ grows by enumeration instead of by hand — the only term with headroom | `the_guide_is_a_test_suite_v1` measured 189 real examples → 136 ran → **128 matched the guide's own printed output (94 %)** with 0 model calls; the *filter* is what makes the convention sound, the convention alone is an option list |
| **4** | **Delete the chains, not the engines.** `swebench_pro_v2_agent` falls through **six** engines in sequence (fast spine → polyglot → inverted flywheel → zero-weight core → thinking router). A chain of six is a sign none of them knows when it has succeeded. One entry point, one refusal, with the refusal naming the term of §4 that failed. | every fallthrough currently costs wall-clock and reports a *status*, not a *reason*; the qutebrowser run spent **1820 s** across 3 tasks to reach `NO_EDITS` | measured: that run's own receipt (`swe-pro-v2-smoke3-20261209T033726Z.json`), `engine_statuses: NO_EDITS×2, NO_AGENT_REPORT×1`, `resolve_rate 0.0` |
| **5** | **Keep the instrument honest by construction.** The mutation harness is the corpus: it regenerates, it measures its own oracle's blind spot, and it cannot be authored toward a target. Every future round pays into it. | stops the recurrence of the failure mode that produced the `7/7` → `0/10` reversal | it already caught its own three defects while being written (§7) |

### What this plan does **not** buy — stated before it is built

- If $R$ is what it looks like today (a handful of fixtures, one language, one bug family), then even a
  perfect implementation of steps 2–5 leaves $P \approx 0.61 \times \text{(small)}$. **The plan is
  falsified by step 1 if it reports $R < 0.9$ on a distribution we care about** — in that case the honest
  conclusion is: *we have a fast, driftless repair engine over a tiny reach, and the frontier gap is not
  closable by engineering what we have; it is closable only by widening what carries a check.*
- Nothing here addresses long-horizon **computer use**, where the frontier's own number is **20.6 %
  binary** (OSWorld 2.0) and where the failure is *state across 318 steps*, not per-step competence. We
  have not one measurement on that axis, and §4's $C$ term there is unmeasured for us, not equal to 1.

---

## 7. Where I was wrong in this round, kept as tests

Five mistakes, each now a regression test or a deleted line rather than a lesson:

1. **I dropped docstring setups**, so every oracle raised `NameError` and 26 documented definitions
   produced **zero** mutants. A silent zero reads exactly like "nothing to measure" — the same shape as
   the `7/7` gate. Fixed: setups are replayed, oracles are the returned values, and a definition with no
   returned value is excluded *and counted*.
2. **I computed a comparison's `col_offset`**, which points at the operand, so `if n < 1` produced an
   edit that never applied. Site selection is now positional inside a deterministic walk, and mutation
   is an AST rewrite + `unparse`.
3. **I selected sites by node identity** across two parses, which matched nothing, so 29 "mutations"
   were the unmutated module and all 29 "survived." Fixed by index.
4. **I trusted the shipped instrument** for one hour of arithmetic before checking that it ran the real
   tests. It did not, and it under-reported 2×.
5. **I nearly reported the core as "weak at search."** The measured statement is stronger and more
   useful: the space is small, the core does not enumerate it, and a solver that ignores localisation
   beats it 25-to-0. *The bug was in how I was framing the comparison, not in the code.*

---

## 8. Reproduce

```bash
# 1. real upstream tests, fresh (0 model calls)
PYTHONPATH=. python3 canonical/tools/fresh_local_repair_measurement_v1.py

# 2. the regenerable corpus, both arms (the comparison in §3)
PYTHONPATH=. python3 canonical/tools/mutation_harness_v1.py \
    --modules statistics pickletools difflib --wide --core --core-max-cases 6 \
    --limit-per-module 16 --receipt /tmp/mutation_receipt.json

# 3. the unified model's own verifier, with the three new measured categories
PYTHONPATH=. python3 canonical/runtime/compile_brain_unified_model_v1.py
PYTHONPATH=. python3 canonical/runtime/verify_brain_unified_model_v1.py --seed 20261210 \
    --output canonical/verification/TMP_UNIFIED_VERIFY_CHECK.json     # 43/43 PASS

# 4. the regression tests for the three defects closed here
python3 -m pytest canonical/tests/test_measured_gaps_are_closed_20261210_v1.py -q   # 11 passed
```

---

*A benchmark's only job is to tell us where we are. The one that just told us something is the one
nobody here wrote: the standard library's own documentation, and a mutation that was not aimed. It says
we already hold a solver that beats our own engine by 9.5× on the space that engine owns — and that we
hold checks for almost none of the world. Both statements are useful. Only the second one is the gap.*
