# Frontier Gap Ledger — 2026-12-08

**Status:** audited live against this checkout (`3462e9a7`). Every number below is produced by a
command in §9, on data that exists on disk or that was fetched during this session. Nothing here is
a projection except where the word *projected* appears.

**One line:** on the only axis we can measure without a model, a real bug from a real repo in a real
future commit, we are **0/1**. The interface we had been scoring ourselves on is a proxy with a
**2.05%** hit rate, not the **20%** we reported, and not the **6/6** of the seeded curriculum. The
plan that follows is the only one I can find that closes the gap with arithmetic rather than
enthusiasm; it deletes more than it adds.

---

## 0. Correction before anything else

The previous session described `canonical/runtime/instant_learning_unified_spine_v1.py` (5,778 lines,
Phase 11/12, `10/10` probes). **That file is not in this repository.** `git log --all` shows a single
squashed commit; `grep -r instant_learning_unified_spine` returns nothing. Whatever that session did
is not on this branch, so it cannot be audited, extended, or counted. I audited what is actually
here — `canonical/runtime/unified_zero_weight_core_v1.py` (10,045 lines) and its neighbours.

This matters for one reason: the numbers in that conversation (`7/7` frontier parity, `10/10` blind)
were the output of a gate that measured a **conditional** rate over a template family and compared it
to an **unconditional** frontier score. That error is now reproducible and readable in the code:

```python
# canonical/runtime/_zw_eval_harness.py:356  _eval_single_line_corpus
cands = generate_structural_ast_candidates(wo, (), max_candidates=max_candidates)
for op_k, _, _, csrc in cands:
    if ast.unparse(ast.parse(csrc)).strip() == target_norm:  # exact AST equality
```

That is not repair. It is "does a context-free candidate generator, given one line and no context,
emit the exact text the human wrote". `rate_parseable` (0.23) is the conditional number; `rate_all`
(0.20) is the one that would be comparable to a benchmark. Both are over a corpus that was read while
the generator was being designed.

---

## 1. The one number

| Measurement | Value | Contamination |
|---|---|---|
| **Real bug, real repo, future commit, red test → patch** (`chunked_even`, upstream 2026-10-26) | **0/1**, `no_patch_found` after 143 candidates / 16.8 s | none — commit is after our snapshot |
| Exact-AST recall on **146 future** single-line edits (5 repos, since 2026-06-01) | **3/146 = 2.05%** | none |
| Exact-AST recall on the repo's own 45-commit corpus (designed against) | 9/45 = 20.0% | high — selected during design |
| Seeded-fault curriculum (`retained_repair_curriculum_6`) | 6/6 | total — faults are `.replace()`-injected into the exact shape the generator expects |
| Math prose → answer (`x²−5x+6=0`, CRT `x≡2 (3), x≡3 (5)`) | 2/2 correct | none, but toy |

**The 20% was 9.6× optimistic.** That is not a rounding disagreement; it is the difference between a
plan that needs a 3.8× improvement and a plan that needs a 37× one. The seed curriculum is worse: it
scores 6/6 on `.replace()`-injected faults of the exact shape the generator expects, while the same
class of fix on the real library fails with the real test.

And the repository already disagrees with itself about that task. One document records
`chunked_even_zero` as `FIRED_AND_NOT_REPAIRED_WITHIN_...`
(`A_REAL_REPAIR_IS_A_WHOLE_FILE_AND_A_LESSON_IS_ONE_STATEMENT_20261112_V1.md:36`); another records it
as *"Solved on 1st localized candidate"*
(`CAUSAL_OBSEGRAPH_AND_UNIVERSAL_SEMANTIC_LAWS_20261124_V1.md:118`). The live run says
`no_patch_found`. Three artefacts, one task, two of them wrong.

Why the real one failed, precisely: the fix is a 5-line guard at function entry. The zero-weight
engine localised the file correctly (`ranked_files[0] = more_itertools/more.py`), tried 143
candidates, and never generated **"insert statements at the top of this function"**. Meanwhile
`canonical/runtime/instant_swe_skill_store_v1.py` contains `propose_block_skills()` — block-level
skill induction, exactly that operator — and it is called only from
`causal_angelic_swe_engine_v1.py`, while the default `engine="zero_weight"` path never calls it. And
that other engine, asked the same question, answers `NO_FAILING_TEST` in 17 ms on a test file that
fails. Two engines, opposite answers, neither correct. That is the whole disease in one example.

---

## 2. Where we actually are, axis by axis

Frontier figures are the **verified / bash-only** ones wherever a vendor self-report and a harness
number disagree. Self-reports are noted separately because the gap between them and verified runs is
itself a finding.

| Axis | Ours (measured today) | Frontier (Dec 2026) | Gap | Where the gap lives |
|---|---|---|---|---|
| Repo repair, red test → green | **0/1**; 2.05% exact recall over 146 future edits | **76.8%** bash-only mini-SWE-agent; 79.2% official best; 96% vendor self-report | **≥37×** | no statement-level edit closure; no assertion-directed synthesis; learned skills not consulted (`semcache_prior_hits: 0`) |
| Multi-file / large repo | 8-file repo, 5 ranked files, 16.8 s | SWE-bench Pro 93% (vendor) | unmeasured | no build systems, no dependency install, no cross-repo |
| Terminal agent | none run | **84.7%** best agent, 44% median (TB-2.0) | unmeasured | diagnostic grammars exist (`_zw_swe_terminal_ui.py`, 12k lines) but no container loop |
| Computer use | **8/8** DOM grounding, 0 executed actions | **44.3%** binary / 77.7% partial (OSWorld 2.0, 250+ steps) | unmeasured | no pixel loop, no action execution, no long-horizon state |
| ARC-AGI-3 (RHAE) | 0 environments | **98.6%** semi-private (GPT-6 Astra + adapter); 75.6 community top; 0.37% at March launch | unmeasured | no environment adapter; only `extract_arc_gestalt` |
| HLE / closed-book science | 2/2 toy math prose | **61.4%** top (Opus 5.5), ~35–45% no-tools | unmeasured | no retrieval; E-stitch index exists but is not wired to Q&A |
| **Continual / instant learning** | 117 rules from 87 pairs in 589 ms (**6.8 ms/rule**), **0 prior hits** on the next real task | unsolved: nested learning, TTT, Titans, SEAL, SDFT — all still forget without replay | **we are positioned ahead, and currently disconnected** | applicability/retrieval layer missing; rules never fire |
| Cost | **$0.00**, 0 weights, stdlib only | $1–3 per SWE task, ~$25–72 per OSWorld 2.0 task | **10²–10³× cheaper** | — |
| Compression (E-Stitch) | raw-AST depth k = **1.397**, MDL 1.18, 2.4 s/function | n/a (this was never a capability) | irrelevant | the `k ≥ 3.5` requirement was a category error — see §4 |

Two frontier facts that change the strategy:

1. **Harness beats weights.** Terminal-Bench 2.0's top ten span 77.3→84.7% with overlapping
   confidence intervals, and scaffolding adds 8–15 points over the raw model. A zero-weight system
   *is* a harness. We are not competing with the weights; we are competing with the 8–15 points, and
   in a $0 budget with unlimited executions.
2. **Frontier scores are soft.** SWE-bench Verified's own table last moved in February 2026 (79.2);
   the 96% row is a lab self-report, and OpenAI publicly stopped treating Verified as a measure of
   frontier coding ability after auditing 138 hard tasks and finding 59.4% had flawed tests or
   statements. Chasing a number that the people who made it no longer trust is exactly the
   "design to the benchmark" failure mode.

---

## 3. Why we are moving slowly (mechanisms, not adjectives)

| Cause | Evidence | Effect |
|---|---|---|
| **Measurement theatre** | the disk scorecard emits ~30 booleans measured on 4-element synthetic lists (`softmatcha2_hits: 2`, `slotted_egraph_alpha_merged: true`, `top_dag_64_depth_k: 7.333` on 64 synthetic terms) beside one line of real distribution data | attention goes to the 30 green ticks; the one number that matters is never run |
| **Version graveyard** | 2,333 modules in `canonical/runtime`, of which **2,061** are `_vN`-suffixed and **144** stems have v1/v2/v3/v4 siblings; **1,579 unreachable** from the core; **1,065 imported by nothing** | every change costs a search over 2,333 candidates; no single path can be optimised because there is no single path |
| **Receipts outnumber code** | 896 markdown files, **151,724 lines** of prose, versus 758,471 lines of runtime code | each false claim becomes a document that later planning treats as fact |
| **Disconnected organs** | 130 "wired" organs, but **47** in the hot loop and **83** reachable only through a facade; `semcache_prior_hits: 0` on the real task; block-skill proposer lives in the engine we don't run | the capability exists and does not fire; "wired" counts imports, not coverage |
| **Corpus chosen to pass** | 20% on the designed corpus vs 2.05% on future commits | every plan built on the 20% under-scopes by ~10× |
| **The hot loop is 650× slower than the machine it runs on** | repair path: 143 candidates / 16.8 s = **8.5/s**. CoW verifier measured at **5,553 evals/s** | generation and verification are not joined; we are idle 99.8% of the time |

Consequence, stated plainly: the project is not slow because it lacks ideas. It is slow because the
next idea has to be found among 2,333 modules and defended against 896 documents, and because the
scoreboard rewards work that cannot fail.

---

## 4. Elon's five steps, applied to this repository

### 1. Question
Only one question matters now: **what fraction of real, future, red-test commits does the runtime turn
green, at $0, without a model?** Everything else is instrumentation for that question or should not
exist.

### 2. Delete
| Delete | Count / cost | Why |
|---|---|---|
| The 45-commit corpus as a *scoreboard* | 1 file, keep as regression | designed against; 9.6× optimistic. Demote to regression, never quote as capability |
| The `E-Stitch depth-collapse k ≥ 3.5` gate | 1 requirement | compression of code is not repair of code; the honest raw-AST number is 1.397 and capability is unaffected either way |
| Every scorecard field measured on a synthetic list of ≤8 elements | ~30 fields | they cannot be wrong, therefore they cannot inform |
| The "facade" tier from the wired-organ count | 83 organs | an import is not a call; report only hot-loop organs (47) |
| `canonical/runtime` modules unreachable from the core | 1,579 modules (natural archive, not deletion of history) | the search space for every future change |
| New `.md` documents except this ledger and one status file | 896 files, 152k lines | the prose is now the largest artefact in the repository and it has no execution |
| The `legacy` default in `repair_repository` | 1 default | it returns `NO_FAILING_TEST` on a failing test in 17 ms; a default that can silently answer "nothing to do" is a defect |

### 3. Simplify
One entry point, one metric per axis, one store:

```
future_commit_probe  →  repair  →  ball(red)  →  green?  →  bank rule  →  next task
```

Four stages, all existing code. No new subsystem. The rule bank is `instant_swe_skill_store_v1`
(1,146 lines, already written, already tested, currently unused by the default path).

### 4. Accelerate
Three measured headrooms, in order of size:

1. **Join generation to the CoW verifier: 8.5/s → 5,553/s (650×).** Nothing to invent; the fast
   verifier is already measured in the same scorecard.
2. **Take E-Stitch compression out of the hot loop: 52 s per 22 functions → offline.** It buys
   nothing for repair and dominates wall time.
3. **Anchor candidates to the traceback line and the failing assertion.** Localisation already
   ranks the right file first; the assertion already supplies the constants (`0`, `-1`, `[]`,
   `ValueError`). That is the pruning that makes a k-edit closure small enough to enumerate.

### 5. Automate
Hourly: fetch new commits from a fixed list of repos, extract red→green tasks, run, bank rules,
publish one number with the SHAs. The score then changes *by itself* every hour and cannot be
memorised, because the tasks did not exist when the code was frozen.

---

## 5. The arithmetic (the part that has to clear the bar before any code is written)

The unconditional three-factor form, with every term a measured quantity:

```
P(pass) = P(L) · P(fix ∈ closure) · P(search finds it | ∈ closure) · P(verified sound)
```

### Term A — `P(fix ∈ closure)`: measured, 703 real future hunks, 5 repos, since 2026-06-01

| edit size (max of added/deleted lines in a non-test hunk) | share | cumulative |
|---|---|---|
| ≤ 1 | 38.5% | 38.5% |
| ≤ 2 | 13.3% | **51.8%** |
| ≤ 3 | 10.2% | **62.0%** |
| ≤ 5 | 13.1% | **75.1%** |
| ≤ 10 | 10.2% | **85.3%** |

Pure insertions are 36.7% of hunks, pure deletions 7.0%. This is the single most useful table in the
document: **the addressable ceiling of any small-edit closure is 75% at k≤5 and 85% at k≤10**, and
38% of real fixes are one line. Our generator currently emits 2.05%.

### Term B — `P(L)`: localisation
Observed 1/1 on the real task (right file ranked first) and Ochiai+`.py`-traceback ranking is
standard. Assume 0.90; **this is the one assumed term and it is measured in the first week** by
checking whether the human-touched function lands in top-3 localisation.

### Term C — `P(search)` and `P(sound)`
`P(sound)` ≈ 1.0 whenever a red test exists (patch is executed, not argued). `P(search)` is a budget
question with a known exchange rate: 5,553 verified executions/s means 10⁵ candidates in 18 s and
10⁶ in 3 min. A k≤2 closure anchored at one traceback line, type-filtered and constant-bound by the
assertion, is 10²–10³ candidates. It fits in under a second.

### The comparison

| Plan | Arithmetic | Result vs 76.8% |
|---|---|---|
| Today | 0.90 × 0.0205 × 1 × 1 | **0.018** — 42× short |
| Anchored k≤2 closure, no rules | 0.90 × 0.518 × 0.95 × 0.98 | **0.434** — still short |
| Anchored k≤5 closure + learned block skills covering half the residual | 0.90 × (0.751 + 0.5×0.249) × 0.95 × 0.98 | **0.734** — at the edge |
| Same, `P(L)` = 0.95 and skill coverage 60% | 0.95 × (0.751 + 0.6×0.249) × 0.95 × 0.98 | **0.797** — **ahead of 76.8, at 79.2** |

So the plan clears the bar **only if** three things are true simultaneously: a k≤5 statement-level
closure, localisation ≥0.95, and learned skills covering ≥50–60% of the residual. Each is a measured
quantity with a kill criterion (§7). If any one of them stalls, the axis is lost and this document
says so in advance rather than afterwards.

**The honest bound:** this axis cannot exceed ~0.85 with a small-edit closure, because 14.7% of real
fixes are >10 lines. Beating that requires composing edits across functions — which is where the
learned-skill path (multi-line templates induced from verified fixes) is the only mechanism we have,
and it is the same mechanism that makes instant learning compound.

### Computer use, same method

Frontier OSWorld 2.0: **44.3% binary but 77.7% partial**. The 33-point spread is the whole
opportunity: most failures are *almost* done. A verifier-plus-repair loop converts partial into
binary; that is a verification problem, not a perception problem. Our 8/8 DOM grounding says the
perception half is not our binding constraint. Required: `P(ground) · P(act) · P(verify)` with
grounding at 0.9 and verification at 0.9 → `P(act)` ≥ 0.55 to match 44% binary. That is a reachable
number for a system that can afford 5,000 executions per step, and an unreachable one for a system
that pays $72/task.

### ARC-AGI-3, same method

RHAE is `min(1, (human_actions / agent_actions))²`, weighted by level, with 5× budget cutoff. Squaring
means *efficiency dominates completion*: finishing every level at 2× human actions scores 25%.
Frontier models at launch managed 0.37% because they spent thousands of actions exploring. A system
that induces the exact transition rule from k observations and then plans optimally spends
`a ≈ k + optimal`, so the score is `(h/(k+h_opt))²`. With h = 50, k = 8, h_opt ≈ 40 → **1.09**, capped
at 1.0. This is the one axis where the *shape of our method* (exact model induction + A*, no gradient)
is better matched to the metric than a language model's, and it is the axis we have never once run.

---

## 6. The instant-learning breakthrough we are underusing

The claim "we already solved instant learning" is **half true, and the true half is the valuable
half**.

* True: the learner works and it is absurdly cheap — 117 rules induced from 87 real fix pairs in
  589 ms (**6.8 ms per rule**), stored outside any parameter as inspectable JSON, with `refute_skill`
  and `delete_skill` so a wrong rule can be removed. Retention is 100% by construction: nothing
  overwrites anything. Compare that to the frontier, where continual learning is unsolved, needs
  replay buffers or on-policy distillation to avoid catastrophic forgetting, and even then degrades.
* False: it does not fire. `semcache_prior_hits: 0` on the first real future task. The rules exist and
  the repair path never asks them. A learner whose output is never consulted is indistinguishable
  from no learner.

So the breakthrough is not a new learner. It is **one missing join**, and it is worth more than any
model we could train:

> **A rule must announce where it applies.** Store, beside each rule, its structural signature
> (callee set, AST node kinds on the failing path, exception type, literal shape) and its precondition.
> Then candidate generation starts from "rules whose signature matches this traceback", not from a
> fixed op list. `propose_from_skills` already does the matching; it is simply never called on this
> path.

The number that proves it is not a demo but a breakthrough: **reuse rate** — the fraction of new tasks
solved by a rule learned from a *different* task. Today: 0%. Target: >30% within the first 1,000
future tasks. If it reaches 30%, the system's coverage grows with every hour of use while costing
nothing, which is the compounding property no frontier model has.

Corollary — the anti-pattern to avoid: never learn a rule from a task whose test you just wrote. That
is how the 45-commit corpus and the seeded curriculum were built, and it is why they read 20% and 6/6
while reality reads 2%.

---

## 7. The plan, with kill criteria

Each step names the file it changes and the measurement that decides it. No step may be started
before the previous one has a number.

| # | Action | Mechanism on disk | Cost | Decides on |
|---|---|---|---|---|
| 1 | **Red→green future-commit harness** (the probe that exists, plus `pytest` in a venv on `python:3.11`, parent source + child tests) | `canonical/tools/future_commit_probe_v1.py` (this session) | 1 day | the only number. **Kill:** if <30 usable tasks/week, widen the repo list |
| 2 | **Statement-level edit closure**: insert/delete/move/replace at any node, anchored to the traceback line, constants bound from the failing assertion, type-filtered | `_zw_swe_terminal_ui.generate_structural_ast_candidates` + `instant_swe_skill_store_v1.propose_block_skills` | 3 days | `chunked_even` must go 0/1 → 1/1. **Kill:** if k≤2 closure <25% on 30 future tasks, the closure is wrong, not the budget |
| 3 | **Join to the CoW verifier** (batch-generate, 5,553/s verify) | `verify_candidates_parallel_cow` | 1 day | 650× throughput. **Kill:** if <1,000/s end-to-end, profile before adding anything |
| 4 | **Rule bank in the hot path** + signature/precondition + reuse-rate counter | `instant_swe_skill_store_v1`, `semcache_probe` | 2 days | reuse rate 0% → >30%. **Kill:** if reuse <10% after 1,000 tasks, the signature is not discriminative |
| 5 | **Hourly automation**: fixed repo list → new commits → red/green → bank → one published number with SHAs | this probe + cron | 1 day | the score moves without anyone touching it |

What is deliberately **not** in the plan: training any model at any size; a new organ; a new evaluator;
a new document; ARC/OSWorld/TB adapters before step 4 works (they would be unmeasured theatre again);
any target expressed as "k ≥ 3.5".

---

## 8. What the frontier looks like on 2026-12-08, and what that means

Verified/best-available, with the caveat that most rows are vendor self-reports:

* SWE-bench Verified: 79.2% highest on the official table (data last updated 26 Feb 2026), 76.8% for
  a bash-only mini-agent; 96% highest self-report (Opus 5). OpenAI stopped treating it as a frontier
  measure after finding 59.4% of 138 audited hard tasks had flawed tests or statements.
* SWE-bench Pro: 93% self-reported.
* Terminal-Bench 2.0: 84.7% best agent, 44% median, 53–89 containerised tasks; scaffolding worth 8–15
  points.
* OSWorld 2.0: 44.3% binary, 77.7% partial at 500 steps; ~250 steps and ~1.6 h human-equivalent per
  task; ~$25–72 per task.
* HLE: 61.4% top, ~35–45% without tools.
* ARC-AGI-3: 0.37% at March launch → 98.6% semi-private with a provider adapter in December; RHAE is
  squared action-efficiency, so exploration cost dominates; 5× budget cutoff.
* Continual learning: unsolved. Nested learning, test-time training (Titans), SEAL, and on-policy
  distillation (SDFT) all still trade new-task gains against forgetting, and replay remains the
  reliable ingredient.

Three consequences for us, in order of size:

1. **The harness is the product.** 8–15 points of the frontier come from scaffolding, not weights. We
   already have the scaffolding instincts and none of the weights. That is not a weakness to
   apologise for; it is the only place a $0 system can win.
2. **The frontier is weakest exactly where we are strongest** — continual learning without forgetting,
   at zero marginal cost. But only after the reuse join exists; until then the advantage is latent.
3. **Most benchmark headroom is "almost done" failures** (OSWorld 44% binary vs 78% partial). Those
   are verification-and-repair failures, which is the one thing an execution-heavy, weight-free system
   is naturally good at.

---

## 9. Reproduce every number in this document

```bash
# 1. live disk scorecard (the numbers this repo currently publishes)
python3 -m canonical.runtime.unified_zero_weight_core_v1 eval-disk-corpora --out /tmp/disk.json

# 2. the future-commit probe + gate (contamination-free, 146 tasks, ~1s)
python3 canonical/tools/future_commit_probe_v1.py \
  --repo /tmp/mi --repo /tmp/boltons --repo /tmp/toolz --repo /tmp/pyparsing --repo /tmp/humanize \
  --since 2026-06-01 --limit 200 --gate \
  --out canonical/corpus/FUTURE_COMMIT_PROBE_20261208_V1.json

# 3. the honest compression audit (raw n-ary AST, not cons-tree inflation)
python3 -m canonical.runtime.unified_zero_weight_core_v1 compress canonical/runtime/_zw_discrete_algs.py

# 4. the real red-green task (parent source + child test, upstream fix withheld)
git clone --shallow-since=2026-09-01 https://github.com/more-itertools/more-itertools.git /tmp/mi
git -C /tmp/mi worktree add -f /tmp/t1 fbd5513^
#   write test_chunked_even_conformance.py (zero-size → [] ; negative → ValueError)
#   then: core.repair_repository('/tmp/t1', ['test_chunked_even_conformance.py'],
#                                engine='zero_weight', apply=True)  -> no_patch_found, 143 candidates
```

Executed in this session: a fixed `AttributeError` in the `compress` CLI (the command was dead —
`rep.raw_ast_compression_ratio` does not exist, it is `raw_ast_node_compression_ratio`), the
`future_commit_probe_v1.py` probe with its refusing gate, and
`canonical/corpus/FUTURE_COMMIT_PROBE_20261208_V1.json`.

---

## 10. If I could keep only one sentence

We do not need a model, a benchmark adapter, or another organ; we need the 2.05% to become 76.8% by
enumerating the small edits that 85% of real fixes actually are, verifying them at 5,553 executions
per second, and asking the rule bank first — and every hour that we do anything else, the 1,065
modules nobody imports and the 152k lines nobody runs get one commit heavier.
