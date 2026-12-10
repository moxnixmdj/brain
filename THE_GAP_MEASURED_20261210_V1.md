# The Gap, Measured — 2026-12-10

**Authority: NONE.** Sandbox measurements on the tree at `94692d6c` + the two commits named below.
No capability is registered, no family flips, no receipt is claimed, `truth.achieved` untouched.
Every number here was produced by a script in this repo, by execution, on 2026-12-10. Where I could
not run a thing, I say so and give the reason instead of a number.

This document exists because the previous answer to "where are the gaps" was two lists of opinions
and one stale table. Both were avoidable. The instrument is now the first thing written, not the last.

---

## 0. The one-sentence answer

Our bottlenecks, in order, measured: **(1) coverage — the system produces no answer a caller can
use for a plain request it has not seen: 0/60, and 0/164 on external code; (2) the green light lies —
9 of 60 goals end in a PASS status and not one of those envelopes carries an answer, so the system
reports success about its own audits instead of about the request; (3) retrieval→routing — 0.87–1.00
recall on the module that solves a thing, 0.30 routing the request toward it; (4) chain churn — tests
pin file hashes, so edits red unrelated suites.** Everything else that looked like a gap (missing
engines, missing organs, "58/98 dormant") is not on the measured critical path.

---

## 1. What the frontier looks like today (fetched this sitting, not remembered)

| benchmark | frontier today | source (fetched 2026-12-10) |
|---|---|---|
| SWE-bench Verified | saturated; top 95–97%, board archived 2026-09-01 | Vals AI via [morphllm](https://www.morphllm.com/best-ai-model-for-coding) |
| SWE-bench Pro | 80.0% vendor (Fable 5), best independent ~61.5% | [1](https://www.morphllm.com/best-ai-model-for-coding) |
| Terminal-Bench 4.1 | 71.2% ±2.9 (Copilot Fusion, 66 tasks) | [5](https://snorkel.ai/leaderboard/terminal-bench/) |
| OSWorld-Verified | 86.1% (Qwen3.8 Max) / 85% (Fable 5) ; best benchmark-run 82.6% (Holo3) | [1](https://benchlm.ai/benchmarks/osworld-verified) |
| OSWorld 2.0 | 44.3% binary / 77.7% partial (Opus 5, max) | [5](https://snorkel.ai/leaderboard/os-world-2-0/) |
| ARC-AGI-3 (standard harness) | 81.2% (Fable 5.2), 70.3% (GPT-6.2 Astra) | [2](https://iqmetrics.org/news/arc-agi-leaderboard/) |
| ARC-AGI-2 | 92.5% (GPT-5.6 Sol) | [5](https://greenflagdigital.com/insights/top-ai-models-ranked/) |
| Humanity's Last Exam | 73.2% (Fable 5.2) | [4](https://llm-stats.com/benchmarks/arc-agi-3) |

Two structural facts from this sitting's research that matter more than the tables:

* **The verifier, not the generator, is the bottleneck.** NVIDIA's Mid-Harness holds the generator
  fixed and swaps verifiers: 50.0% → 68.0% Pass@1 on TerminalBench-Lite, N=8. Same candidate pool
  ([1](https://agihunt.info/en/papers/2609.39982)). The self-verification cliff widens with
  capability: GPT-5.4-mini pass@8 54.7% but self-best@8 41.9% ([4](https://lacuna.tiptreesystems.com/work/the-self-verification-cliff-generation-outpaces-self-selection-in-frontier-llms/wrk_84e113c2dfec85e6abb6659e486cf8cf)).
* **Self-play with zero human data already beats human-data RL for SWE.** SSR (ICML 2026): a 32B
  model injecting and repairing bugs in Docker images, no issues, no test parsers — +10.4 on
  SWE-bench Verified, +7.8 on SWE-bench Pro vs the human-data baseline
  ([3](https://arxiv.org/abs/2512.18552)). The best bugs are *reverts of the repo's own history*
  ([4](https://lacuna.tiptreesystems.com/work/toward-training-superintelligent-software-agents-through-self-play-swe-rl/wrk_524a95df76e7a72679d7d59c84cfd60a)).

Take both seriously and the shape of the plan changes: the asset that matters is a **verifier that
can grade code it did not write**, plus **a way to manufacture fresh tasks from repositories we
already have**. We have both, unrouted.

---

## 2. Where we actually are — eight fresh measurements

All commands are re-runnable; each is a file in the tree, none writes a receipt.

### 2.1 The front door (this is the gap that was hiding in plain sight)

`canonical/audits/front_door_reach_probe_v1.py`, 60 fixed plain-English goals:

| quantity | 2026-12-10 |
|---|---|
| R1 a callable candidate in the route's top-5 | 0.967 |
| R2 the top-1 candidate accepts the request (`solve()`) | **0.000** |
| R3 the top-5 walk gets past an input-blocked candidate | 0.900 |
| R3 the top-5 walk returns an envelope that *carries an answer* | **0.000** |
| goals with any PASS/SOLVED status anywhere in the walk | 9/60 |
| goals whose PASS carried a usable answer | **0/60** |

Two findings, and the second one cost the first its headline.

**The failure signature is never "we do not have it".** It is
`FAIL_CLOSED__ENGINE_INPUTS_MISSING:size_bytes` on the top-1 candidate while four runnable
candidates sat in the same route (17/60 goals were input-blocked this way). The front door now walks
the route in the router's own order (`canonical/runtime/route_chain_v1.py`, one file, no engine, no
model, no store).

**And the walk immediately handed back a lesson I had to accept instead of the win I wanted.** The
first stop rule was "first PASS status". Measured, that reported 10/60 — and all 9 "new" solves were
engines reporting PASS about *their own* audit:

| goal | what "passed" | what it measured |
|---|---|---|
| check whether a string is a palindrome | `PASS__BENCH_COMPLETE__ALL_INSTANCES_PASS` | the frontier-bench harness ran its own instances |
| detect cycles in a directed graph | `PASS__WORLD_FINGERPRINT_COMPUTED` | a rule-expiry engine fingerprinted a world |
| implement binary search | `PASS__RECEIPT_BACKED_BOUND_CAPABILITY_EXECUTED` | a proof-instantiation search executed |
| implement LRU cache eviction | `PASS__ZERO_SCREENSHOT_ACTION_CACHE_VERIFIED` | an action cache verified its cache |
| generate a UUID from a namespace | `PASS__ISOLATED` | an OS-kernel-isolation prober isolated |
| read an Excel workbook and update one cell | `PASS__REWRITE_THEORY_MINED` | an introspector mined a theory |
| schedule tasks with dependencies | `PASS__WORLD_FINGERPRINT_COMPUTED` | as above |
| reverse a linked list in place | `PASS__PROTOCOL_LIFT_AND_ORACLE_VERIFIED` | a protocol lifter verified *its* oracle |
| reverse the words in a sentence | `PASS__PROTOCOL_LIFT_AND_ORACLE_VERIFIED` | as above |

Not one carried an answer to the goal that was asked. The stop rule is therefore **structural, not
a prefix**: a candidate counts only when its envelope carries a non-empty `answer` / `output` /
`code` / `solution` / `program` / `edited_source` / `patch` **and** its status says PASS/SOLVED;
anything else is `PASS_WITHOUT_ANSWER` and is skipped. With that rule: **10/60 → 1/60 PASS
(unchanged from before the walk), 0/60 carrying.**

So the front door was not the bottleneck — it was a *gate that opens for the wrong thing*. That is
strictly more valuable: `PASS__BENCH_COMPLETE__ALL_INSTANCES_PASS` answering a palindrome question
is the same failure mode that produced Phase 11's `7/7` vs the real `0/10`, now caught in one
measurement pass instead of one phase later. It also means the walk stays (it costs ~90 lines and
removes the input-block death), but **it buys 0 points until a carrier exists** — the answer has to
come from §2.2, not from §2.1.

### 2.2 New code from nothing (the real wall)

`canonical/audits/first_party_blind_measure_v1.py` + external HumanEval (164 tasks, MIT,
sha256 `1d49078b…`, unmodified, args+docstring rows only, official `check()` run in a fresh
interpreter, no candidate or solution shown to the system):

| arm | pass@1 | what it shows |
|---|---|---|
| `none` (self-test) | 0/164 | the instrument scores nothing for nothing |
| `stub` (answers only the published example) | 0/164 | visibly-right answers are refused |
| **`brain_oe`** — the repo's own bottom-up OE synthesizer, 2 s/row | **0/164** | the composer can fit rows; it cannot compose what these tasks need |

The reason is not search budget. Same synthesizer, 19 hand-built tasks whose answer is a *short
expression over one argument*:

* fit on all rows: **13/19** in ~10 s total
* but **correct only by accident**: `count_even` → `2 % len(x)`; `any_neg` → `0 in x`;
  `max_index` → `len(x) - 2` (all three happen to fit the fitting rows)
* leave-one-out (the answer must survive a row it never saw): **1/9**

That second number is the honest one, and it is the cleanest statement of the wall we have ever
had: **our zero-model composer fits, it does not generalize, and it has no way to notice the
difference.** 88 of the 164 tasks ship no worked examples at all, so a composer is unreachable for
half the set by construction.

### 2.3 Repair — the one place we are genuinely real, and its ceiling

* `canonical/swe_kernel/swe_bench_local_harness_v1.py`: 8/8 arms pass, the overfit-literal arm is
  **refused**, memory ablation shows held-out pass unchanged by the store → the store is not what
  carries the repair, the executed test is.
* `canonical/tests/test_historical_repair_transfer_v1.py`: 13/13 pass (230 s). Real boltons /
  more-itertools fixes, upstream test bodies unchanged, `0 model_calls`.
* HumanEvalFix (recorded, real, 100 bugs, 2026-11-12): solver **53/100**, of which **20 are the
  published fix** and 17 pass the tests but are wrong on an extra input.
* The 87 real merged fixes in `canonical/corpus/real_fix_pairs_20261119_V1.json` need **median 2
  edit regions** (30/87 are one region, 21 need ≥5). Prior work measured our grammar at
  `can_rename_a_name: false`, `REACH = 0.2978`, and 75.2% of fix pieces are rebuilt by no operator
  any other task produced.

So: **P(repair | tests, in-family) ≈ 0.5. P(fix is right beyond the tests) ≈ 0.36.** Both real.
Neither is reach.

### 2.4 Retrieval of the "hidden capability" — the non-obvious-names claim, measured

`find_source` recall@1 on 30 random indexed modules:

| query kind | recall@1 |
|---|---|
| module's own summary text (ceiling) | 0.967 |
| module's own name | 1.000 |
| **hand paraphrase of what it does, identifiers stripped** | **0.867** |

and the router was replaced by `route()`-concept-match on 20 goals, where the *right family*
appeared in the top-10 for **6/20**. Two different facts, and the difference is the whole point:
**naming is solved (0.87–1.00); routing a literal request to a family is not (0.30).** The hidden
capabilities are not hidden from search; they are hidden from the front door.

### 2.5 Memory — one real path, nothing routes to it

The teach-by-example path works: `teach_edit_by_example("return a - b" → "return a + b")` applies
in 3.2 ms, 0 model calls. It also reproduces the exact 9/10 failure from the earlier probe when the
edit is a 2-line context match (`except:` → `except OSError:` over a different body →
`FAIL_CLOSED__NO_UNIQUE_EDIT_MATCH`). Nothing in `route()` ever reaches it: `memory_operation`,
`recall`, `teach_edit_by_example` are not candidate engines.

The persistent store holds **6** crystallized skills for the whole tree
(`canonical/astra_runtime/tmp/verified_skills_v1.sqlite`), each with `verified_hits=1` and
token-skeleton patterns like `return ?id0 + ?id0 * ?id1`. That is the memory the system actually
has: six lessons, ever.

### 2.6 What "instant learning is solved" provably is not

The one place we own the axis outright — exact one-shot *retention* — is documented and re-verified
here: 30/30 replay, 228/228 compositions legal, 0 false alarms (recorded harness, re-run this
sitting). And the limits are just as well documented: **0/10** real actions had their *condition*
identified from one demonstration at k=1,2,4; contrasts buy a condition only where the deciding fact
is observable (0.9464) and cannot where it is not (0.5833). Instant learning is retention, not
identification. Any plan that assumes otherwise is planning on the wrong asset.

### 2.7 Continuous integration is currently a random variable

* `canonical/tests` collects **25,364 tests** with **44 collection errors** before running
  (`pytest canonical/tests --collect-only`: 285 s, errors from missing `cv2`, etc.).
* A uniform random sample of **60** test files: **438 passed, 11 failed, 2 errors** — 78% green.
* Causes of the sample's reds, inspected one by one:
  * `ASTRA_RUNTIME_BLOB_DRIFT` — a guard pins `astra_runtime.py`'s git blob. Any edit to that file
    reds the suite *by design*.
  * `test_compilation_is_deterministic` pins the model artifact's digest; adding two files moved
    2827 → 2828 modules and 462 → 468 entry points, so the committed artifact had to be
    recompiled (done; 62/62 now pass in that file).
  * 9 other failures are ordinary assertions.
* `pytest` is **not installed** in this sandbox image (stdlib-only). It was installed for this
  sitting; the image should carry it or the CI numbers here cannot be reproduced by anyone else.

**Consequence that matters for velocity:** every file we add both changes the model artifact digest
and, if it lives under `canonical/tests`, can move the suite's baseline. That is not a reason to
stop; it is a reason to batch and to stop pinning hashes of files that are meant to change.

### 2.8 Size, honestly

| | count |
|---|---|
| `.py` files / lines | 7,270 / 1,956,299 |
| `canonical/runtime` modules | 2,776 (49 ≥ 2,000 LOC, 102 ≥ 1,000) |
| tests | 3,103 files |
| GitHub workflows | 343 |
| root `*.md` documents | 549, of which **98** are referenced by any `.py` |
| source-index modules / entry points | 2,828 / 768 |
| unrunnable on this host (declared deps missing) | 34 |

549 root documents and 343 workflows are, by any honest reading, inventory that no longer pays rent.
98/549 being reachable from code is the number to use when someone says "it is written down".

---

## 3. What must exist for a system with no weights to be called capable

Stripped to what the measurements above demand, and nothing else. Each line is either built and
unrouted, or provably missing.

| # | thing the system must do | why this and not more | current state, measured |
|---|---|---|---|
| 1 | **Decide**: route an arbitrary request to a family, then walk the route | R1 0.967 vs R2 0.017 — the decision was the loss | walk DONE (§2.1); family-decision 0.30, **missing** |
| 2 | **Compose**: produce a program from a spec the pool does not already contain | §2.2: 0/164 and 1/9 LOO | composer exists, **insufficient** |
| 3 | **Check**: decide correctness without being taught the answer | frontier §1 says this is the lever; our repair arm already refuses overfit patches | exists in repair, **not wired to composition** |
| 4 | **Remember**: one demonstration → a reusable, verify-then-store, revertible lesson | §2.5: 6 skills ever | path works, **store is empty by neglect, not by design** |
| 5 | **Manufacture**: make fresh tasks from repos we have | SSR beats human data with zero labels | corpus exists (87 real pairs, swap/vandalism generators), **not a loop** |
| 6 | **Act**: a real environment with a real refusal surface | everything else is a proxy for this | adapters exist; Docker/display absent — **blocked, said so** |

Six lines. That is the whole model. There is no seventh line that needs a billion parameters, and
the two-line version ("a model, then scale") is how a repo ends up with 1.9M lines.

---

## 4. The plan, after Question → Delete → Simplify → Accelerate → Automate

### Delete (do this before anything else)

| delete | evidence it is not load-bearing |
|---|---|
| the 451 root `*.md` that no `.py` references | 98/549 referenced; the rest are reports about reports |
| any candidate branch in `solve()` that only works when the caller pre-parses its JSON | 17/60 goals died on `ENGINE_INPUTS_MISSING` from exactly these |
| hash-pinning guards on files that are meant to change (`ASTRA_RUNTIME_BLOB_DRIFT` and its kin) | they red CI on every legitimate edit; a guard that fires on progress is a tax |
| the "template list grows by one `elif` per task" habit | the `0/10` probe's root cause; restated, not re-litigated |
| re-deriving what a route already offered (candidate scoring in the front door) | `route_chain_v1` is 90 lines and needs none of it |

### The four things to build, in dependency order (each is a *class*, not a task)

**A. Family decision (Fix #1) — the cheapest missing point.**
`route()` returns the right *family* for 6/20 requests (§2.4). One function: score candidates
against the request's **typed signature and verb** extracted from the prompt (arg names from the
signature, return type from the annotation, verb from the sentence) instead of BM25 over ids. Target
on the same 20: **≥14/20**. Cost: one file, no model. Risk if wrong: a bad top-1 is now cheap,
because the walk refuses and moves on.

**B. Typed composer (Fix #2) — the actual wall.**
Today: untyped bottom-up OE with scalar terminals → 13/19 fit, 1/9 LOO, 0/164.
Needed: (i) a pool that contains the four things real code is made of — comprehensions/folds,
method calls on the argument's type, string/sequence slicing, and `if/else` — (ii) **types gate the
pool before enumeration** (the repo has this: `typed_invention_v1`, unrouted), (iii) **the
composer's own output is checked against rows it did not fit** (LOO is the stop rule, not a
post-hoc metric). Target, on the same instrument: **≥10/164** and **≥6/9 LOO** before anything is
promoted. No model, no weights: this is pool + types + stop rule.

**C. Wire the memory (Fix #4).**
The teach-by-example path and `SkillStoreV2` exist; nothing routes to them. One route family
(`LESSON_*` goals), one write on verified repair (already implemented and tested in the historical
curriculum), one read before composition. Target: the store grows from 6 to ≥50 lessons over the
87 real pairs **with `verified_hits` incrementing on reuse** — and the ablation in
`swe_bench_local_harness_v1` must then *show* a difference between empty and seeded (today it does
not, which is honest and must change or the memory is decoration).

**D. The manufactory (Fix #5) — the only path to frontier scale without labels.**
We already have: 87 real verified fix pairs, a vandalism/fault-injection generator, an honest
oracle (`stdlib_cow_test_runner_v1`), a CoW zygote pool (~1.5 ms forks). What is missing is the
*loop*: inject → attempt → keep what passed untouched neighbors → ship failures back as harder
tasks. This is the one place where the frontier's own recipe and our assets line up exactly, and it
is also the only mechanism that grows coverage without a generator model.

**Blocked, said plainly:** OSWorld 2.0 / Terminal-Bench / SWE-bench Pro need Docker and a display.
`docker: command not found` here. No number is claimed for them.

### Accelerate & Automate

* One command that re-runs §2.1–§2.4 and prints the deltas (`front_door_reach_probe_v1`,
  `first_party_blind_measure_v1`, `swe_bench_local_harness_v1`). Run it before and after every
  change; a change that does not move a number is not a change.
* Batch edits: one PR = one measured delta, because each PR recompiles the artifact and can move the
  pinned baseline. 343 workflows and 3,097 test files are not an accelerator; the three instruments
  are.

---

## 5. The pre-action math, with the mistake from Phase 11 fixed

Phase 11 compared a **conditional** accuracy inside our template family against the frontier's
**unconditional** score. The correct decomposition, applied to every claim in this document:

```
P(real pass) = P(the request lands in a family we route)          A
             × P(we have a checker for that family)              B
             × P(the composer is reachable and correct | A, B)    C
             × P(it survives checks we did not fit)                D
```

Measured today: A = 0.30 (6/20 concept is the closest honest proxy we have; route R1 0.967 is *not*
A — it only says a callable was in the list) · B: exists for code repair and geometry, absent for
free composition · C = 0.15 (R3-solved) and **0/164** on unseen code · D = 1/9 LOO.

So our current real pass rate on unseen requests is **0.00 carrying answers in 60**, and on unseen
code **0/164**. Against a frontier that is 95%+ on saturated coding sets, 71% on Terminal-Bench 4.1 and
44% on OSWorld 2.0 binary, we are **not within an order of magnitude on general requests**. Saying
anything else would repeat the exact error that produced `7/7` vs `0/10`.

That is the number the plan has to move, and it is a product, so the plan is ordered by **leverage
per line of code**:

| action | which factor it moves | measured anchor | projected |
|---|---|---|---|
| ship the walk (done) | C (reachable candidates) | input-blocked 10/60 → 7/60 | **0 pts on real pass — the walk has no carrier yet** |
| make PASS mean "carries an answer" (done) | the instrument itself | 9 false greens /60 → 0 | **stops us from banking a fake +9** |
| family decision | A | 6/20 → ? | 0.30 → 0.70 on the same 20 (target, not a claim) |
| typed composer + LOO stop | C·D | 1/9 LOO, 0/164 | 6/9 LOO, 10/164 (target) |
| wire memory | D (reuse a verified lesson instead of re-deriving) | 6 skills | ≥50, hits incrementing |
| manufactory | A (families we have never seen) | 0 generated tasks in the loop | unbounded tasks from 87 seeds |

Even if every target lands, our honest position is: **competitive on repair-with-tests, not on
general composition.** That is a true statement about a system with no weights, and it is the only
kind of statement worth putting in a gate.

---

## 6. What to do now, in order (no steps skipped)

1. **Family decision** (one file, one target, the same 20-goal probe). Measure, keep only if A moves.
2. **Typed composer + LOO stop**, measured on the same HumanEval instrument and the 19-expression
   LOO set. Keep only if it moves both.
3. **Wire the memory** and make the ablation in `swe_bench_local_harness_v1` actually separate
   empty from seeded, or delete the memory claim.
4. **Manufactory loop** on the 87 real pairs, with the neighbor-test guard already built.
5. Only then: recompile the artifact, re-run all three instruments, and write the new numbers into
   this document *with the date and the command that produced them*.

Nothing in this plan needs a generator model, a parameter count or a new engine. If it did, the plan
would be wrong.

---

## 7. Reproduce it

```bash
python3 -m canonical.audits.front_door_reach_probe_v1 --json /tmp/reach.json
python3 -m canonical.audits.first_party_blind_measure_v1 --arm none   --limit 20
python3 -m canonical.audits.first_party_blind_measure_v1 --arm stub   --limit 20
python3 -m canonical.audits.first_party_blind_measure_v1 --arm brain_oe
BRAIN_DISABLE_ROUTE_HOP=1 python3 -c "…solve() over canonical.audits.front_door_reach_probe_v1.GOALS…"
python3 -m canonical.swe_kernel.swe_bench_local_harness_v1 --json /tmp/h.json
python3 -m canonical.runtime.route_chain_v1 --goal "compute the median of a list of numbers"
python3 -m canonical.runtime.compile_brain_unified_model_v1     # only when the source tree moved
```

All zero model calls, zero network, $0.00.
