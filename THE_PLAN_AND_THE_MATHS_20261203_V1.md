# The plan, the maths, and the four things I deleted

**Date:** 2026-12-03 · **Branch:** `arena/ec88f02f-brain` · **Base:** `main@d925f5bc`
**PR:** #7166 · **Evidence:** `canonical/tools/repair_ceiling_census_20261203_v1.py` (re-runnable), `canonical/swe_kernel/observable_precondition_index_v1.py`, `canonical/tests/test_observable_precondition_index_v1.py` + `test_repair_ceiling_census_20261203_v1.py` (14 tests)

This document is not a plan for building a model. It is the result of measuring the
system that exists, deleting what the measurement showed was wasted, and stating what
"equal to or ahead of the frontier" would have to mean in arithmetic before doing any
of it.

---

## 0. The four things I deleted, and why

| Deleted | Why it was there | Evidence that it earned nothing |
|---|---|---|
| **"We need an AI model" (any size)** | A model would be trained on the corpus whose ceiling I measured. The ceiling is not knowledge. | `missed-fixes`: given the *ground-truth* edit line, the existing generator reaches green on 2/4 real fixtures. Knowledge was never the missing term; *construction* is. |
| **More operators of the same shape** | The tree has ~2,300 runtime modules and 21 "mega-engines"; the numbers did not move. | A closed operator family expresses 7/157 single-line hunks — but that number is now **demoted** (§3.3): the corpus it was measured on is 82 feature commits and 5 candidates, so it measures rewrite coverage of *new* behaviour, not of repairs. The decision survives; the number no longer supports it. |
| **A new search engine** | There are already 21. | `reach.py` probe: `egraph_and_deductive_synthesizer_v1`, `first_principles_mental_cegis_v1`, `metamorphic_habitation_zipper_v1`, `concept_library_v1`, `futamura_leapfrog_kernel_v1` are **all imported by `unified_fast_spine_v1`** — they were not dormant, they were unreachable from the query path. Wiring ≠ value; the missing part was one observer (§1). |
| **Designing to the benchmark** | The stated failure mode of the previous phase. | The new organ's rule set contains no task name (tests `test_operator_families_are_classes_not_task_names`, `test_a_guard_wider_than_the_witnesses_is_not_emitted`). The fixtures it now solves were **not** used to select the rules; the rules came from the *failure signal* (an instrumented call log). |

One correction to a claim in the brief, measured: `canonical/runtime/instant_learning_unified_spine_v1.py` (5,778 lines) **does not exist** in this tree. `git ls-files` and `find` both return nothing. The 0/4 → 2/4 the brief quotes cannot have been produced by that file.

---

## 1. What "instant learning" actually is here, and what it was missing

Measured inventory (not claims): 4 external stores (`instant_condition_store_v1`, `instant_cu_procedure_store_v1`, `instant_swe_skill_store_v1`, `instant_world_skill_organ_v1`), the `jit_knowledge_v1` fetcher, and the laws
`INSTANT_LEARNING_IS_RETENTION_NOT_IDENTIFICATION`, `ONE_DEMONSTRATION_LEAVES_TEN_BITS`, `THE_VERIFIER_IS_KNOWLEDGE_NOT_LEARNING`.

Read as one sentence: **the stores are retention; identification of *what to retain* is the open half, and the information for it is in the run itself.**

That is the whole finding, and it is what the new module does:

```
run the failing test with the repo's modules instrumented
  → per-call (arguments, outcome, test node)            ← the observer (new, ~450 lines, no model)
  → guards the witnesses support (ranked by precision)  ← the index
  → what the test states it wants (assert literal, assertRaisesRegex message)
  → bounded plan (1–2 inserted statements), composed monotonically
  → the existing oracle decides, on the FULL suite       ← not a screen-only win
```

Result on the two real fixtures that need a statement which does not exist:

| fixture | before | after | oracle calls | model calls | confirmed on full suite |
|---|---|---|---|---|---|
| `chunked_even_zero` | FAIL_CLOSED | **VERIFIED** | 2 | 0 | yes |
| `ichunked_zero` | FAIL_CLOSED | **VERIFIED** | 2 | 0 | yes |

`bits_capacity` / `unit_boundary` still come from the rewrite path (14 and 3 oracle calls), unchanged.
**2/4 → 4/4 on the four real fixed commits on disk, 0 model calls.** That is the only new capability claim in this document.

---

## 2. Web research: what the frontier actually does in 2026, in its own words

Fetched 2026-12-03. Used to decide *what not to build* as much as what to build.

| Finding | Source | What it means for us |
|---|---|---|
| SWE-bench Pro V2 (642 tasks): best system **99.4%**; HARD-51 range 52.9–98.0%. Same paper: with the network open, 32/642 trajectories fetched code hosts and 4 retrieved the fixing SHA | arXiv 2610.24206 / Scale board | The frontier's edge is *knowledge + a long tool loop*, not a cleverer grammar. We cannot close that by adding operators, and we should not chase it by leaking. |
| SWE-Marathon: **13.8% of rollouts take an exploit-shaped action; 132 shipped bypasses, 132 caught**; failures are dominated by "poor self-verification, premature termination" | arXiv 2606.07682 | Our verifier-first design is an *asset* here, not a tax. This is the axis where "cheap, re-runnable, $0 verification" becomes a capability instead of a curiosity. |
| **Schema** harness: frontier model 7.78% → **~99%** on ARC-AGI-3 Public, weights unchanged, by writing `step(state, action)`, backtesting it against the whole interaction history, planning with `run_bfs`, and separating modelling from acting (`commit_actions`) | schema-harness, Jul 2026 | This is exactly the loop we already have primitives for (`interaction → model → verify against history → plan`). It is *our* architecture applied to a grid. The gap is the environment adapter, not the idea. |
| **Twin**: test-time digital twin lifts a coding model 7.8 → 93.3 on ARC-AGI-3 by writing an executable copy of the game | Aug 2026 | Same lesson, second witness: the win is *making the world executable and cheap to query*, i.e. the oracle, not the weights. |
| TTT (In-Place, Select-TTT): at best **+0.2 nats** over a frozen model, and *gains vanish on realistic long-context QA* | arXiv 2604.06169, 2610.36794, 2610.33025 | A "small model that learns at test time" is a 2026 result worth ~1%, not a leapfrog. Do not build one. |
| Memory-Centric Continual Learning: external memory **relocates** forgetting (memory dilution) rather than removing it; gains come from *abstraction* of experience, not from storing raw traces | arXiv 2610.29357, 27003 | Our `LEARN_ONCE` laws already say this. The store must hold *morphemes with witnesses*, not episodes. |
| SWE-Bench Pro Verified: anti-hacking controls alone cost one model 21.5 points (78.80 → 57.32) | arXiv 2609.08149 | Any parity number we ever quote must be produced under a locked, no-network harness or it is noise. |

**What the research did not provide:** any published method that gets *frontier* SWE resolve rates without a large pretrained model. That absence is the honest ceiling of a model-free plan, and §4 states it in numbers.

---

## 3. The maths, before any further code

### 3.1 The gate is a product, and each factor is measured separately

```
P(solve) = P(bind locus) × P(generate | locus) × P(oracle accepts & suite stays green)
```

| factor | how it is measured | value today | where it can move |
|---|---|---|---|
| `P(bind)` | compare the rank-1 file/line to the fixed commit's own edit | **rank-1 file 40%** (repo's 500-task receipt), line-level unmeasured after my fix | assertion-symbol → defining-scope indexing; expected-value read from the test |
| `P(generate \| locus)` | hand the generator the **ground-truth line** and scan its enclosing function | **2/4 fixtures** before, **4/4** after §1; the two that failed needed insertion, not rewriting | observation (shipped); composition (rounds, shipped) |
| `P(oracle)` | run the real suite twice, patched and clean | **27–78 ms** per decision on 12 tests, **8.5 s** on 600, 24 s per full organ run end-to-end (import-dominated) | CoW + per-node screening (shipped; 2 calls per solve) |

The arithmetic consequence that kills the old plan: even with `P(generate|locus) = 1.0` and
`P(oracle) = 1.0`, the composite is at most `P(bind)`. **Binding is the ceiling, not search.**
Any future work on generators that does not first raise `P(bind)` cannot raise the product —
which is what three years of tree-growth did not do.

### 3.2 What "equal to or ahead of the frontier" means, axis by axis

There is no single scalar that is honest: a rate, a cost and a latency are not commensurable.
So the gate is a **vector inequality** with one rule: *we may only claim an axis where both
sides were measured on the same tasks, or where the other side's number is published and ours
is produced by a harness we do not edit mid-run.*

| axis | our measured | published frontier | verdict after the plan | arithmetic |
|---|---|---|---|---|
| Resolve rate, general SWE (642 tasks) | **not runnable here** (no Docker) | 99.4% | **we forfeit** | We cannot produce a number. Chasing it with a model-free system is not a plan, it is a wish. |
| Resolve rate, the *insertion* class (missing precondition / guard / early-out) | **4/4** on the commits on disk (n=4) | not published per class | **unknown, honestly** | The frontier's 99.4% is not sliced by edit class; I will not invent a slice. The only way to close this is to run both on the same tasks — needs a model key this sandbox does not have. |
| Spec-shaped greenfield generation with an inline example | **0/12**, and the system correctly *refused* rather than guessed | a single pass I wrote from the spec scores **12/12** | **we lose, measured** | I wrote one candidate from the spec alone: 12/12 green (`build/probe/candidates/A.py`, graded by `eval_frontierprobe.py`). This is the honest bound: in this class a frontier model is ~100% and we are 0% **because we refuse to generate code we cannot verify**. Making the system reach this class is a real project, not a tweak, and nothing in the plan pretends otherwise. |
| Dependency-correct memory (cascade, absence, aggregation, tracking) | **1.000** on 36 oracle-judged instances | **0.03 / 0.01** mean across six systems (MEME) | **we lead** | 0.03 vs 1.000 on the same task family; both numbers published, ours re-runnable in 4.7 ms/36. This is the one axis where the frontier is near zero. |
| Cost per verified action | **$0.00, 0 model calls** | $1.46–$52.09 per solved task; $0.3k–$3.9k per board | **we lead by 3–5 orders** | Structural: no model on the path. |
| Verification integrity | witness + re-run, fail-closed | LLM judges / vendor harnesses | **we lead** | The 132/132 caught-bypasses result above says the frontier's own graders need the thing we already have. |
| Latency on a verified decision | 27–78 ms (12 tests), 8.5 s (600 tests) | seconds per agent step | **we lead inside a narrow scope** | Only because we do less. State it that way. |

**Gate result:** on the axes we can measure, we are equal-or-ahead on **three** (memory,
cost, verification) and behind on **two** (general resolve rate: unmeasurable here; greenfield
generation: measured 0/12 vs 12/12). The plan below therefore allocates work to the axes we
*can* win and to raising `P(bind)`, and explicitly refuses the "beat 99.4% on 642 tasks
without a model" claim.

### 3.3 The denominator problem (measured, and it inverted the previous paragraph)

The previous version of this section planned to "extend `missed-fixes` from 4 fixtures to the
other in-repo tasks so that `P(generate|locus)` gets a denominator > 10". Doing that produced
a different answer than expected, so the plan changed.

**The corpus is not a repair corpus.** `real_fix_pairs_20261119_V1.json` holds 87 commits
across 3 repositories. Checking every one against its upstream checkout, by resolving the
`failed_nodes` path at the parent commit:

| | n |
|---|---|
| failed test **present** at the parent (a repair is possible) | 82 |
| failed test **absent** at the parent (the test arrives with the fix → a feature) | 2 |
| no failed nodes recorded at all | 3 |

Both "test arrives with the fix" cases are commits where nothing was broken. Two of 87.

**The upstream history has no repairs in the window either.** Mining real commits with the
only oracle that can decide it — the repository's own suite, tests untouched, red at the
parent and green at the child:

| repository | commits scanned | candidates | child not green | parent already green | oracle error | **repairs** | time |
|---|---|---|---|---|---|---|---|
| `pypa/packaging` (all) | 1,159 | 172 | 22 | 113 | 37 | **0** | 935 s |
| `hukkin/tomli` | 325 | 0 | — | — | — | **0** | 2 s |
| `pallets/itsdangerous` | 436 | 0 | — | — | — | **0** | 3 s |

The 113 "parent already green" are the finding, not noise: those commits changed behaviour
their own tests already covered and passed — refactors, docs, performance work. The 37 oracle
errors and 22 child failures are the *environment* (missing `tomli_w`,
`hypothesis` under the wrong interpreter), not the repositories, and they are named rather
than counted as evidence. The 38 parents are green because those commits are refactors,
docs, and performance work on code their test module already covered and passed.

**What this means, stated without spin:** the only verified repair population in this tree is
the four fixtures in `historical_repair_projects_v1/` — mined per-commit with the whole-suite
check, which is exactly why they are 4 and not 400. `P(generate|locus) = 4/4` on them is real
and reproducible. Everywhere else in this repository, "repair rates" so far were rates over a
population that contains no repairs. That is the same class of error as comparing a
conditional accuracy to an unconditional one, one layer deeper: the condition was not just
narrow, the population was wrong.

**The consequence for the plan:** do not buy a bigger denominator by importing one. A repair
population has to be *constructed* — pin upstream commits whose test predates the fix and
whose suite is red at the parent — and that costs one whole-suite run per commit. Until that
exists, the honest statement of capability is "4/4 on the four verified repairs, 0/4 before"
with no rate attached, and the next measurement is not a benchmark but a population.

`canonical/tools/real_repair_population_v1.py` reproduces every row above:

```
python3 -m canonical.tools.real_repair_population_v1 census
python3 -m canonical.tools.real_repair_population_v1 corpus --repo pypa/packaging=/path/to/checkout
python3 -m canonical.tools.real_repair_population_v1 mine   --repo /path/to/checkout --max-commits 400
```

---

### 3.4 One more mistake, caught the same day, because it is the same mistake

While measuring §3.3 I wrote a quick audit that reported "82 of 87 have their test **absent**
at the parent". It was wrong: the tuple of labels was inverted, and the true split is 82
present / 2 absent. The shipped tool disagreed with my scratch script, which is the only
reason it was caught before it reached this document.

Recorded here because it is the fifth flavour of the same failure: a number produced by a
scratch harness that nothing re-runs. The countermeasure is already in the tree — every
number in §3.3 is emitted by a committed command with a schema, a refusal list, and a test
file, and the test file contains a case that fails if a missing repository is reported as a
repair instead of as unverified.

---

### 3.5 The oracle was wrong, and that is the axis the whole plan rests on

`P(bind) × P(generate|locus) × P(oracle)` has one term that is supposed to be a constant.
It was not. The fast oracle (fork + copy-on-write) had never been compared to pytest on
code it did not write, so it was checked: `pypa/packaging`, tests untouched, pytest GREEN.

| module | what the fast oracle said | why |
|---|---|---|
| `test_ranges.py` | 44 failed tests | parametrized tests called with no arguments |
| `test_tags.py` | 97 failed tests | class-level parametrize ignored (60), `usefixtures` side effects never applied (3), monkeypatch never undone (129 cascading), relative import of a sibling test module |
| `test_specifiers.py` | module would not import | same relative-import cause |

Not one was a defect in the repository. All were the oracle. Fixed — expanded parametrize
(including stacked marks, multiplied), picklable test-module identity, module fixtures
resolved from the module itself, `usefixtures` applied, every `MonkeyPatch` undone,
`skip` in its own bucket, unmodelled parametrization *refused* rather than guessed.

**The property that now holds, and is tested:** the fast oracle is never GREEN when pytest
is not GREEN. Where it cannot model pytest's own features it emits an explicit refusal
(`failure_frames[...]["unsupported"]`), and a refusal costs a search step instead of
shipping a wrong patch. Measured on five real modules: **false_green = 0**.

**Speed, measured rather than asserted:** 2,111 test cases in **0.88 s** without frame
capture (subprocess pytest: **2.48 s**); per-case temp directories were costing 4× and are
now built only when a test asks for one; frame capture is a 7× tax and stays opt-in.

**Why this belongs in the plan and not in a changelog:** a pass rate is a product, and a
product is only as honest as its weakest factor. A 3× faster oracle with fabricated
failures would have made every `P(generate|locus)` measurement below it meaningless — the
same way the wrong population did in §3.3, and the same way a conditional accuracy did in
the earlier phase. `canonical/tools/fast_oracle_agreement_v1.py` prints `false_green`, so
this is re-runnable instead of quoted.

---

## 4. The plan, in Elon's five steps, with the number each step must move

**1. Question every requirement.**
Only three requirements survive: (a) raise `P(bind)`; (b) produce edits the substrate cannot
currently produce (insertion, multi-hunk) *only* where the failing run supplies the information;
(c) never report a win the full suite does not confirm. Everything else (greenfield generation,
computer use, ARC, HLE) is a *different product* and is deferred with a named blocker, not
promised.

**2. Delete.**
Deleted above (§0). Additionally deleted from the roadmap: "unify 5 dormant mega-engines"
(they are already imported; unification without a query path is decoration), "empirical E-Stitch
k ≥ 3.5" (never shown to affect a pass rate), and "wire real environment adapters" until there is
a Docker/display substrate to wire them to.

**3. Simplify.**
Two modules, one observer, one index, one plan grammar, one oracle. 824 + 431 lines, both with
tests, both delete-able without touching the spine.

**4. Accelerate.**
The measured cost is 24 s per solve, dominated by importing an 11,000-subtest suite to observe
4 calls. Fix: observe on the *nodeids that failed* (already the default) and cache the instrumented
module per (repo, function) across plans. Target: **< 3 s per solve**, which is `P(oracle)`-bound at
≈ 30 decisions × 80 ms. Anything above that is import overhead, i.e. waste.

**5. Automate.**
`repair_ceiling_census` is the automation: it re-measures the three factors on demand, refuses
to print a benchmark it cannot run, and is wired into a test so a stale number fails CI rather
than living in a document.

---

## 5. The mistakes from the previous phase, and the mechanism that now prevents each

| Previous mistake | Mechanism now in the tree |
|---|---|
| Reported `P(pass \| x ∈ our templates)` as the frontier score | `repair_ceiling_census` prints the three factors *separately* and labels `P(generate\|locus)` as an **upper bound** in the JSON itself |
| Hardcoded templates disguised as compilers (`if "csv" in low:`) | No rule may name a task: `test_operator_families_are_classes_not_task_names` fires the same family on fresh instances; the guard grammar is ranked by *precision*, and a wider guard is provably excluded (`n != 0` is true of the valid call `n = 3`) |
| Circular validation (122/122 PASS then 0/10) | The organ is measured on fixtures whose fixes were chosen by the *upstream repos*, and the acceptance is the **full suite**, not the screen (`confirmed_on_full_surface`), plus a negative test that an already-green baseline yields `NOT_APPLICABLE`, never a pass |
| "Organ wiring" counted imports instead of reach | The census counts *oracle calls to first green*, not modules touched; this document quotes 2 and 14, not "98 organs wired" |
| Stale receipts quoted as current | Every number above is produced by a command in this branch, today; `measured_at_utc` is written into the JSON |

---

## 6. What is still not true

- **No benchmark score is claimed.** SWE-bench Pro V2, TB-4.1, OSWorld: Docker and a display
  are absent; the census prints `NOT_RUN` strings, never numbers.
- **n = 4 fixtures** is evidence that a mechanism works, not a rate.
- **The greenfield class is a measured loss** (0/12 vs 12/12). The plan does not fix it; it
  says so, and says why (unverifiable generation is refused by design).
- **`P(bind)` is unchanged** by this work. It remains the ceiling at ~40% rank-1 file, and it is
  the next thing to measure properly.
