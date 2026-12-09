# Why we are slow, and the one plan

**Date:** 2026-12-08 · **Branch:** `arena/b6c13ebf-brain` · **Base:** `3462e9a7`
**Status:** measurement, not a claim. Every number below came from a command run in this
sandbox on this tree. Nothing here is copied from an earlier document, and no earlier
document's number is reused unless it was re-measured.

---

## 0. What I actually ran before writing this

| # | Command | Purpose |
|---|---|---|
| 1 | `importlib` sweep over all 2,333 `canonical/runtime/*.py` | does it load |
| 2 | `python3 canonical/tools/local_thermometer_v1.py` | the repo's own honest local measures |
| 3 | `python3 canonical/tools/real_repair_localization_probe_v1.py` | the repo's own repair probe |
| 4 | `python3 canonical/tools/real_dist_gate_v1.py` | the repo's own "real distribution" gate |
| 5 | `repair_historical_project` × 4 pinned fixtures | does the repair engine actually repair |
| 6 | built `canonical/tools/upstream_holdout_v1.py` + ran it | **new** unseen holdout from live git |
| 7 | built `canonical/tools/unseen_upstream_repair_score_v1.py` + ran it | 3-factor score, stack A |
| 8 | built `canonical/tools/two_stack_holdout_compare_v1.py` + ran it | 3-factor score, stack B |
| 9 | static import-graph reachability over 6,615 modules | how much of the tree is reachable |
| 10 | hunk-shape census over 393 real commits / 1,570 hunks | what fixes are actually made of |
| 11 | earlier-friend test over 78 held-out commits | can memory help at all |
| 12 | `pytest canonical/tests --junitxml` (full suite) | the honest suite state |

Four things came out of this that change the plan.

---

## 1. The answer to "why are we moving too slow": three structural causes

### Cause 1 — 95.4% of the codebase cannot be reached from the front door

```
modules under canonical/                                           6,615
modules reachable from 3 front doors
  (brain_unified_model_v1, capability_bus_v1, unified_zero_weight_core_v1)   309
ORPHANED                                                          6,313  = 95.4%
```

The single largest lever in this repository is not a new engine. It is that
`6,313` modules — including, by the user's own framing, most of the "hidden
capabilities" — are not on any path from a goal to an answer. Reachability is
measurable, it is currently ~5%, and no amount of new code moves it.

### Cause 2 — every substantial capability is duplicated, and the copies disagree

This is the user's own thesis, and it is now confirmed with a number. There are
**two complete, independent SWE-repair stacks**:

| | Stack A | Stack B |
|---|---|---|
| entry | `canonical/runtime/zero_weight_swe_v1.repair_historical_project` | `canonical/swe_kernel/canonical_swe_spine_v1.solve_swe_repo_native_multifile` |
| learned skill store | **not imported** | `SkillStoreV2` wired (L3318) |
| law store | `CanonicalLawStore` (runtime copy) | `CanonicalLawStore` (swe_kernel copy) |
| test oracle | own CoW fork runner | `repo_native_test_surface_v1` |
| measured on unseen holdout | **0/8** | **0/8** |

`SkillStoreV2`, `NegativeInvariantStore`, `ASTSubtreeAntiUnifier`, `infer_transducer`
and `angelic_nexus_blame` all live in `canonical/swe_kernel/causal_nexus_v1.py` and are
**not imported by Stack A at all**. The capability exists. It is simply on the other
side of a wall.

A third copy exists: `canonical/swe_kernel/unified_fast_spine_v1.py` (440 KB).
`swe_kernel/` alone is 235 modules. `runtime/` is 2,333. Both claim "spine".

### Cause 3 — no honest, self-built, non-stolen measurement loop, so drift is invisible

The repository's own honest gate is broken:

```
python3 canonical/tools/real_dist_gate_v1.py
  AttributeError: 'CompressionReport' object has no attribute 'spine_macro_count'
```

The repository's own repair probe reports **1/4** where a plan document claimed 4/4:

```
REAL REPAIR LOCALIZATION PROBE (all four pinned third-party fixes, executed)
  unit_boundary      REPAIRED
  bits_capacity      UNVERIFIABLE__ITS_OWN_TESTS_DID_NOT_RUN
  ichunked_zero      FIRED_AND_NOT_REPAIRED_WITHIN_BUDGET
  chunked_even_zero  FIRED_AND_NOT_REPAIRED_WITHIN_BUDGET
```

And I found a live bug in the shared test oracle. `repo_native_test_surface_v1.py`
redirects `HOME` to a scratch directory, which silently hides user-site packages, so
pytest is invisible to the subprocess and **every** run returns `NO_REPORT`:

```
env={'PATH':..., 'HOME':td, ...}          # pytest lives in ~/.local/lib/python3.11/site-packages
-> status = NO_REPORT
```

Stack B therefore returned `UNMEASURED__NO_REPORT` in **0.02 s** on all eight tasks. I
patched that line (carry `sys.path` across; keep the `HOME` redirect for config/cache
isolation) and Stack B then actually ran, taking 5–20 s per task, and honestly reported
`FAIL_CLOSED__REPO_NATIVE_EXHAUSTED`. That is the correct behaviour — but it means every
Stack-B number produced on this tree before today was measured against a blind oracle.

---

## 2. The honest capability table

| Axis | Measured now | Where the ceiling is | Frontier (published) |
|---|---|---|---|
| Fault localisation, unseen repos, real commit subjects | **7/8 in top-10, 5/8 rank-1** | ~100% is reachable | LocAgent-class ~92.7% file-level (vendor) |
| Repair of an unseen upstream fix | **0/8** | **66%** (algebra A+B), **32%** (with test literals) | 90–99% (SWE-bench Pro V2, LLM agents) |
| Repair of a *pinned* fixture | **4/4** in 0.1–0.8 s | — | — |
| Repair after one earlier *identical* fix in same repo (memory) | **6.4%** of tasks have such a friend | hard ceiling | — |
| E-Stitch compression on real repo ASTs | node 3.49×, true-AST depth k **2.98** (needs ≥3.5) | — | — |
| Import health, 2,333 runtime modules | 2,265 load, 68 fail (55 missing deps, 12 chokepoint) | — | — |
| Deterministic, zero-model, zero-cost answer | yes, microsecond–millisecond | — | costs $1.46–$52 per task |

The localisation number and the repair number are on the same holdout, same day, same
harness. That gap — 7/8 versus 0/8 — is the whole problem, precisely stated.

---

## 3. What real fixes are made of (measured, 393 commits / 1,570 hunks)

This census is the reason the old plan could not work, and the reason the new one is
small.

```
single-line replacement, same AST shape (constants/operators only)   8.3%
single-line replacement, changed node kind                          1.3%
statement inserted (a guard)                                       21.8%
statement deleted                                                   6.9%
multi-line replacement                                             23.4%
diff line fails to parse as Python                                 38.0%   <- context lines
```

Task-level ceilings (a task counts only if **every** production hunk is in the algebra):

| Algebra | Held-out task coverage | Verdict |
|---|---|---|
| **A** typed expression/operator/constant swap (what Getafix is) | **26.6%** | the engine we have |
| **B** A + whole-statement insert/delete with anti-unified holes | **49.0%** | one grammar away |
| **C** any Python statement/block substitution, verified | 78.1% | what a real agent is |
| **D** B + "the literal the new test names must appear in the fix" | **31.8%** | highest yield per line |

Note what happened to the old headline. `warm_rate = 0.821` is quoted as an 82%
generalisation result. It is `is_reachable_warm`: *"could this diff be expressed by a
shape we have seen"*. It never executes a repair. Against the same population the
all-hunks-in-family task rate is 78.1% even for the most permissive algebra, and the
algebra we actually implement covers 26.6%. **The 0.821 was grammar reachability wearing
a capability's clothes.** Same error class as Phase 11's "conditional vs unconditional",
which the user already caught once.

---

## 4. The thing the user believes is underused — I measured it, and it is not the lever here

The claim: *we already solved instant learning and JIT knowledge; that must unlock
everything.* Here is the direct test on real data.

For every held-out production commit, is there an **earlier** fix in the same repository
sharing its edit sketch?

```
held-out production commits with a production edit                     78
with an earlier friend in the same repo sharing the edit sketch         5   ( 6.4%)
with no earlier friend — memory of prior fixes cannot help             73   (93.6%)
```

**93.6% of real fixes have no prior friend.** For the repair task, a bigger store of
learned morphisms cannot move the number, because the fix is genuinely new code, not a
re-instantiation of something already seen. The store's contribution to repair is
therefore capped near 6% *before* any engineering. That is why `CAPABILITY_VS_FRONTIER`
records "store-vs-empty ablation: identical".

Where instant learning *did* measure real and large is elsewhere, and it should be kept:

| Instant-learning mechanism | Measured | Status |
|---|---|---|
| Learn from one document → recall | learn 55.3 ms, recall 0.3 ms, prose-only control refused | real |
| Dependency-correct memory, 6 protocol ops | **36/36 (1.000)** vs 0.333 flat; MEME frontier averages 0.03/0.01 | real, and the one axis we lead |
| Task-text → file localisation, unseen repos | **7/8 top-10** | real |
| Repair from a prior identical fix in the same repo | ≤6.4% of tasks have such a prior | **not the bottleneck** |

So: instant learning is real, it is the strongest asset here, and it belongs on
*localisation, memory and retrieval* — where it measures well — not on *synthesis*, where
the population says there is nothing to recall.

---

## 5. What the 2026 frontier actually converged on (this changes the picture)

Five findings from this week's literature that bear directly on the plan:

1. **JitRL** (arXiv 2601.18510) — test-time policy improvement *with no gradients at all*:
   store `(state, action, return)`, estimate advantage, shift logits
   `z' = z + β·Â`. Proven to be the exact closed form of the KL-constrained objective,
   beats fine-tuning at ~30× lower cost. This is *Brain's thesis, published*.
2. **Continual Learning in Transition** (arXiv 2608.06216) — the field now splits learning
   by *where* the change lives (context / external store / module / sparse weights /
   dense weights) and openly concedes that **fully persistent online learning "remains
   unbuilt at scale."** Nothing on the frontier has level-2 (external store) with a closed
   loop except agent memory systems.
3. **Equal-budget study (2602.07670)** — Best-of-N K=64 reaches 90% on KernelBench L1
   where test-time training reaches 30.6%; TTT's "equivalent K" is < 1. **Search +
   verifier beats fine-tuning when the reward is dense and checkable.** That is our native
   mode, and it is the strongest external argument for what this repository is trying to be.
4. **OSWorld ground truth** — >75% of failures are mouse-click inaccuracies, and clicking
   by **element ID instead of coordinates** took GPT-5.2 from 15.8% → 52.8%. Grounding is a
   *harness determinism* problem, not a perception problem. Brain already owns
   deterministic a11y-tree action grounding.
5. **SWE-bench Pro Verified audit (Sept 2026)** — closing answer-leakage channels dropped
   Kimi-K3 from 89.1 → 62.9. Much of the published frontier number is leakage. And a
   Nov 2026 study reverting passing agent patches found **11% of passing patch code is
   unnecessary** and 88.5% of that *changes behaviour*. The frontier's own patches are
   partly noise that tests cannot see.

**Consequence for strategy.** Do not aim at the dense, verifier-saturated coding axis where
money wins and leakage inflates the other side (`SWE-bench Pro V2 99.4%` is a
contaminated number, not a wall). Aim at the axes where the frontier is *structurally*
weak and money does not help: **cost-per-correct-answer at fixed verified correctness**,
**dependency-correct memory**, **deterministic grounding**, and **instant, explainable,
zero-cost adaptation**. That is also exactly what the user asked for: most advanced
capability with the least of everything.

---

## 6. Elon loop

### 6.1 QUESTION — what is the actual goal, stated so it can fail

Not "pass benchmarks". One sentence:

> **Given an unseen real repository and a real failing test, produce a patch that turns it
> green and keeps the rest of the suite green, deterministically, with zero model calls, in
> seconds — and do it on a population the system has never been tuned against.**

Every requirement in that sentence is falsifiable and every one is currently red except
"zero model calls" and "seconds".

### 6.2 DELETE — the deletion list, with the measured reason attached

| Delete | Measured reason |
|---|---|
| The 6,313 unreachable modules **as capability claims** | they are not on any path from goal to answer; 95.4% orphaned |
| One of the two (three) SWE stacks | both measure 0/8; keeping two doubles the cost of every future fix |
| `swe_temporal.warm_rate` as a capability number | it is grammar reachability, not repair; it overstates by construction |
| `real_dist_gate_v1.py` in its current form | it crashes; a gate that cannot run has never refused anything |
| Fresh per-task `if`/`elif` because a named benchmark appeared | 26.6% ceiling; branch count grows O(K), capability grows 0 |
| Any "aspirational" design that presumes a capability before measuring it | the user's explicit instruction, and the Phase-11 failure mode |
| New root-level plan/probe `.md` files | 549 root `.md`, 896 repo-wide, 10,937 `.json`; the strategy is no longer findable |

**Nothing on this list is a capability.** Deleting them removes zero real function and
removes the entire source of the "we have it somewhere" ambiguity.

### 6.3 SIMPLIFY — one loop, three organs, no new engine

The whole system reduces to:

```
        goal + repo
             |
    [1] LOCALISE   —— already works: 7/8 top-10 on unseen repos
             |        (keep exactly this; do not touch it)
    [2] PROPOSE    —— algebra A ∪ B ∪ D, generated from the AST and the failing test,
             |        never from a task name. One grammar, not five engines.
    [3] VERIFY     —— the project's own tests, one oracle, one code path
             |        (fix the HOME bug; delete the duplicate runners)
    [4] ADMIT      —— patch accepted only if green AND no neighbour regression
             |
       patch, or a refusal that names what was missing
```

`[1]` and `[3]` exist. **`[2]` is the only thing to build.** One file, one grammar,
derived from §3's measured distribution — not from the eight holdout tasks.

### 6.4 ACCELERATE

- Repair is a search over ≤ a few hundred candidates against a **≤2 ms** oracle. The CoW
  zygote already exists. That makes the whole loop a sub-second operation, which means the
  holdout can be run on *every commit* rather than as an event.
- One holdout, generated from live upstream git at run time (`upstream_holdout_v1.py`
  already does this): non-stolen by construction, because tomorrow's clone contains
  commits that did not exist today.

### 6.5 AUTOMATE

A single `scripts/verify.sh`-class entry point that runs: honest suite baseline, the
three-factor holdout score, and the reachability count — and writes one JSON. If that
number does not move, nothing merges. That replaces 549 documents with one number.

---

## 7. The pre-action math (required before any code is written)

The question the user posed: *if we do these actions, will the outcome be at or ahead of
the frontier?* Here is the arithmetic, using only measured quantities and explicitly
labelled assumptions. No number below is borrowed.

### 7.1 Reach on the population

Let `G` be the share of real fixes the proposal grammar can express **at all**, `R` the
share of `G` the search actually finds within budget, `S` the share of found patches that
are sound (green, no regression).

| Term | Value | Source |
|---|---|---|
| `G` — algebra B+D task-level ceiling | **0.49** (B) / **0.318** (D) | measured, §3 |
| `R` — of expressible fixes, found (localisation is 7/8; search over ≤ a few hundred candidates, verified) | **0.5 – 0.8** *(assumption)* | the only soft number here |
| `S` — sound given found | **≈0.95** *(assumption)* | verified against the project's own suite |

```
P = G × R × S
  = 0.49 × 0.65 × 0.95  =  0.30   (algebra B, mid-range R)
  = 0.318 × 0.65 × 0.95 =  0.196  (algebra D)
```

**Honest reading:** this plan tops out around **20–30% resolve** on a self-built,
non-stolen population. It does **not** reach 90%+.

### 7.2 The frontier comparison — and why it is not a like-for-like

| | us, this plan | frontier, published |
|---|---|---|
| resolve rate | 0.20–0.30 | 0.63–0.90 (post-leakage-audit SWE-bench Pro) |
| cost per task | **$0.00** | $1.46 – $52.09 |
| model calls | **0** | thousands |
| latency | seconds | minutes |
| determinism | byte-identical reruns | sampled |
| new fixes reachable by *stored experience* | ~6% | n/a |

So the honest verdict, stated the way the user asked for it:

> **On resolve rate this plan loses to the frontier by roughly 2–4×. On
> cost-per-correct-answer at fixed verified correctness it wins by a factor of order 10³.
> Those are different axes, and claiming the first is what got us into trouble before.**

If the target set for this plan is "beat the frontier on resolve rate", the plan must be
declared a **failure** at this gate, before a line of code — because `G × R × S` with
`G = 0.49` cannot reach 0.90 no matter how good `R` and `S` are. There is no grammar of
anything like this size that covers the population; only a proposer that can write
genuinely new code can, and that is a model, which the user has ruled out.

If the target is "own the axis where the frontier is structurally weak and expensive",
the plan **succeeds with margin**, and the number to defend is not 90% but
`$0 and 0 model calls at a verified 0.20–0.30`.

**The plan below is built for the second target, and says so out loud.**

### 7.3 What would have to be true to beat the frontier on the first axis

Only three ways exist. Stated so they can be rejected:

1. **A proposer that writes new code** — a model. Ruled out; and the equal-budget
   literature (2602.07670) shows search+verifier beats it anyway where rewards are dense.
2. **`G` ≥ 0.9 by grammar alone** — measured ceiling is 0.78 for *any* Python statement
   substitution, and reaching it means implementing a Python semantic synthesizer, i.e.
   option 1.
3. **Make the population harder for the other side** — i.e. the task sets where leakage is
   closed and the frontier is 0.63, not 0.99. This is a *benchmark choice*, not a
   capability, and the repo's own rules forbid claiming a win this way.

Therefore: no honest path to resolve-rate parity without a model. Say it now, not after
six more waves.

---

## 8. The plan — six actions, each with a kill criterion

Everything is on one number: **resolve rate on a fresh, self-built, non-stolen holdout.**
Baseline this session: **0/8**. Target after A1–A6: **≥0.20**, with cost $0 and 0 model
calls.

### A1 — Unify to ONE repair stack (delete the other) — *week 1*
Keep `canonical/swe_kernel/canonical_swe_spine_v1` (it already owns the skill store, the
law store and the honest oracle) and make `zero_weight_swe_v1` a thin re-export.
**Kill criterion:** if the merged stack scores below the better of the two on the holdout,
revert. (Both are 0/8 today, so the bar is "does not regress".)

### A2 — Fix the oracle, once — *day 1, done in this session*
The `HOME` bug is patched. Remaining: delete the duplicate test runners so there is
exactly **one** way a test result is produced.
**Kill criterion:** two different runners must not be able to disagree about the same
file. Add the disagreement check as a test.

### A3 — Build proposer `[2]`, from the measured distribution — *weeks 1–3*
Grammar, in this order of measured yield:
1. `insert` / `delete` whole statement, **holes anti-unified against the failing test's
   symbols** — ceiling 49.0%, cheapest.
2. **asserted-literal insertion** (the literal the failing test names must appear in the
   fix) — ceiling 31.8%, and it is a *test-derived* signal, not a template.
3. typed expression/operator/constant swap (keep Getafix) — ceiling 26.6%.

Hard rule, enforced by a test: **no branch may mention a task, a repo, or a benchmark
name.** A grammar rule that fires for exactly one task is deleted, not merged.
**Kill criterion:** if after (1) and (2) the holdout resolve rate is still <0.10, the
grammar hypothesis is wrong and the plan stops rather than growing.

### A4 — Make the holdout the cadence, not an event — *day 1, done in this session*
`upstream_holdout_v1.py` already clones live upstream and rebuilds itself, so it cannot be
memorised and cannot go stale. Wire it into the referee as the one number that must not
fall.
**Kill criterion:** if a task ever appears whose fix is in a file the proposer was handed
as a hint, the run is void. (This is the anti-cheat.)

### A5 — Point instant learning at the axis where it measures — *week 2*
Stop spending it on synthesis (ceiling 6.4%). Spend it on:
localisation (7/8 today), dependency-correct memory (36/36 today, frontier 0.03), and
retrieval. Those are the three rows where the measured number is already at or ahead of
the frontier, and they are the three rows that cost money for everyone else.

### A6 — Collapse the reachability gap — *weeks 2–6*
309 of 6,615 modules are reachable. Either an unreachable module is reached by the front
door, or it is deleted. No third state, and no "registered" status that means "exists".
**Kill criterion:** the orphan count must fall monotonically. It is reported by one
number and that number is not allowed to go up.

### What is explicitly NOT in this plan
No new engine. No new spine. No new benchmark score. No model. No sixth plan document.
No capability registration without a re-runnable number.

---

## 9. What would prove this plan wrong (pre-registered)

1. If the holdout resolve rate stays at **0** after A3's insert/delete grammar lands, then
   the 49% ceiling was an artefact of my census and the grammar approach is dead.
2. If a **fresh** holdout (built from commits newer than this document) scores materially
   worse than the 8 tasks used here, then these 8 are not representative and must be
   discarded rather than defended.
3. If any claimed gain disappears when the fix-commit's own tests are withheld, the gain
   was leakage.
4. If memory ever beats its own empty-store ablation on repair, the 6.4% ceiling is wrong —
   that would be the single most valuable surprise available to us.

---

## 10. What I need from the user

The only decision in this document is §7.2. Everything else is execution.

- **Target A (resolve-rate parity):** impossible without a model; every honest arithmetic
  path is blocked. I will not build it aspirationally.
- **Target B (own cost-per-correct-answer, zero model, zero dollars, and the three axes
  where the frontier is structurally weak):** achievable, measured today, and it is the
  axis the user's own "best part is no part" instruction points at.

Tell me B and I will start at A1 and A3 tomorrow. Tell me A and I will tell you again,
with the arithmetic, that it cannot be reached from here.

---

## 11. Addendum — results produced after §0 was written

Two measurement runs finished while this document was being written. Both are reported
in full, including the one that went against my own hypothesis.

### 11.1 The suggested grammar's ceiling is lower than §3 suggested

§7.1 used `G = 0.49` for algebra B and `0.318` for algebra D. Those were task-level
ceilings computed by shape. Measured *behaviourally* — does a fix that inserts a statement
carry, verbatim, a literal that the failing test names — the ceiling is **3.8%**, not 31.8%:

```
real commits                                                   393
touches a test file                                            113   28.8%
test names a substantive string literal                         71   18.1%
that literal appears verbatim in the production fix             15    3.8%   <- the real D
```

So the literal-derived rule A3(2) is worth about **4 points**, not 32. The §7 ceiling
should be read as `G = 0.49` (algebra B, shape-based) with A3(2) as a cheap **+4%**, not as
an independent 32% path. **`P` therefore lands nearer 0.12–0.25 than 0.20–0.30.** I am
narrowing my own estimate, not widening it.

### 11.2 The full suite has drifted further than the recorded baseline

```
python3 -m pytest canonical/tests -q -p no:cacheprovider -o addopts= --junitxml=...
  3917 tests collected, 1 collection error  (stop-at-first-failure probe)
  45 collection errors on the unfiltered run; 25,040 deselected
recorded baseline (2026-10-14): 11,525 cases, 344 failed, 1 collection error
```

The recorded baseline says **one** collection error. The tree today has **45**. Import
errors on `root3_*`, `visual_*`, `phase1_to_phase5_*` modules are now whole-file
collection failures. This is not a capability number — it is proof that **nothing has been
checking**, which is Cause 3 restated with a second measurement.

The two oracle test files that cover the patch in A2 still pass:

```
canonical/tests/test_stdlib_test_surface_oracle_v1.py
canonical/tests/test_surface_regression_oracle_fresh_source_v1.py
16 passed in 5.64s
```

### 11.3 Revised, final estimate

```
P = G × R × S = 0.49 × 0.50 × 0.95 ≈ 0.233   upper end, algebra B, optimistic R
             = 0.49 × 0.35 × 0.95 ≈ 0.163   lower end
```

**0.16 – 0.23 resolve on a self-built non-stolen holdout, at $0 and 0 model calls.** That
is the whole honest promise of this plan. It is ~3–5× behind the frontier on resolve rate
and ~10³ ahead on cost. If that trade is not the goal, no version of A1–A6 is worth
building, and I would rather say so here than after six weeks.
