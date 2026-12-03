# The benchmark is a query — and the measured math says which plans can reach the frontier and which cannot

**Date:** 2026-12-03 · **Branch:** `arena/363b51b1-brain` · **Base:** `main@d925f5bc`
**Instrument:** `canonical/tools/the_benchmark_is_a_query_v1.py` · **Tests:** `canonical/tests/test_the_benchmark_is_a_query_v1.py` (15/15)
**Receipts:** `canonical/verification/THE_BENCHMARK_IS_A_QUERY_20261203_V1.json` (376 tasks), `..._WHOLE_REPO_SAMPLE_20261203_V1.json` (30 tasks, paired)
**Authority: NONE.** Producer-run, one machine, 2 cores. No model, no parameters, no test executed by this round.

---

## 0. The two things this round refuses

The brief asks for a plan whose *pre-action math* shows parity or better with today's frontier, and for
the plan to be rewritten until it does. This round does the measurement first and reports what it says.

1. **It refuses to claim parity on code repair for a zero-parameter system.** The measurement below puts
   that ceiling at **9.3 %** of real fixes (38.6 % with an unreachable compute budget), against a published
   frontier of 60–99 %. No rewrite of a plan changes a number that is a property of real fixes.
2. **It refuses to design to the test.** Nothing in this round is shaped to pass a benchmark: the tasks are
   mined from ten repositories nobody in this tree chose, the grammar contains no task name (enforced by a
   test), and the tool measures *coverage and reach*, not a pass rate.

What it does instead: build the thing that makes every future round fast and non-circular, measure the
gate honestly, and name the one axis where a zero-parameter system has a real shot at the frontier.

---

## 1. Ground truth about this branch

| Fact | Measured |
|---|---|
| The Phase 11/12 `instant_learning_unified_spine_v1.py` (5,778 lines) | **Not on this branch.** This checkout is a single squashed commit of `main`; the file does not exist. Nothing from that session is available here, and by its own account it was a two-branch `if "csv" in low` lookup table. |
| Repository size | 19,481 files, 371 MB, 2,316 modules in `canonical/runtime`, **693,116 lines** |
| Modules that can prove they run | **8 of 2,174** substantial modules (`CAPABILITY_VS_FRONTIER_20261126.md`) |
| Registered capabilities / engines | 462 / 234 — "entries, not measurements" by the tree's own document |
| Test suite | 11,525 cases: 11,166 pass, **344 fail** (honest baseline 2026-10-14) |
| Branch space | 6,972 branches, 755 open PRs, 0 measured capability rows |
| The tree's own scoreboard | Frontier wins 8–10 axes; we win 3 (verification integrity, cost, narrow-op latency) and 1 on a 36-instance sample (dependency memory) |

The tree already contains the honest answer to "how do we stand": **of the ten axes that decide whether a
system can do computer work, this project has measured none of them.** This round measures one.

---

## 2. Why we are moving too slow — the actual reason

The unit of work has been a 10–15k-line instrument plus a 13k-line essay per round, each measuring one idea
on fixtures the same round wrote. That is two to three days per round, and the measure is circular by
construction. Meanwhile the tree carries 693k lines of runtime, 344 failing tests and 755 open PRs: the
coordination surface is the cost.

**Speed is not a search problem. It is a feedback-loop problem.** The fastest thing available is a real,
external, non-circular measurement that runs in minutes. Nothing else in the process can be made "insanely
fast" while the measure stays circular — that is precisely how Phase 11 scored 122/122 and then 0/10.

The prior session's excuse for stale numbers was "the benchmark repos aren't on disk". GitHub is reachable
from this sandbox (`git ls-remote` 200, API 200, PyPI 200). The excuse is dead.

---

## 3. What this round built: the benchmark is a query

The same law that deleted the world model (r27: the successor is *had*, not predicted) and the repertoire
(r29: the catalogue is re-derived from the machine in 47 s) deletes the stored benchmark. **A real
repository's own history is an unbounded supply of real, external, never-designed-against tasks whose
verifier the repository itself supplies.**

`the_benchmark_is_a_query_v1.py` mines them on demand: clone → find commits that change both source and
tests → base = parent, test patch = the commit's test changes, gold patch = its source changes.

- **376 real fixes from 10 real repositories in 398 s**, including the clones.
- Never stored, so it cannot go stale, cannot be memorised, and cannot be taught to.
- The repository list is an *input*; the analysis path names no repository, identifier or task (enforced by
  `test_the_grammar_names_no_task`).

**The instrument checks itself before it reports.** `instrument_selfcheck()` asserts 13 invariants on trees
whose answer is known by hand. It earned its keep immediately: it caught a shadowed loop variable that made
every subtree size 1 — which had silently turned every structural rewrite into a "detail substitution" in
the first run — and it caught an operator swap being read as a structural rewrite plus a duplicate edit.
Both were fixed in the open. A measuring tool that cannot fail is not a measuring tool.

---

## 4. The measured gate

The gate is the three-factor law of total probability, with every factor measured on real fixes:

$$P_{\text{real}}(\text{pass}) = P(x \in \mathcal{G}) \times P(\text{found} \mid x \in \mathcal{G}, T_{\max}) \times P(\text{sound} \mid \text{found})$$

**Factor 1 — grammar coverage.** Is the real fix's edit script inside a *task-independent* grammar whose
atoms are only what the task supplies (changed source file + changed test files + Python builtins)?

| Measured on 376 real fixes, 10 repos | count | P | 95 % CI |
|---|---|---|---|
| Fix needs an atom that exists **nowhere in the task** (invention) | 231/376 | **61.4 %** | [56.4, 66.2] |
| Fix is inside the closed grammar, any operator | 145/376 | **38.6 %** | [33.8, 43.6] |
| Fix is inside the closed grammar, **cheap operators only** | 35/376 | **9.3 %** | [6.8, 12.7] |
| One single-site edit (k = 1) | 59/376 | 15.7 % | [12.4, 19.7] |
| At most two edits (k ≤ 2) | 109/376 | 29.0 % | [24.6, 33.8] |
| Six or more edits | 190/376 | 50.5 % | — |
| k = 1 **and** closed **and** cheap | 13/376 | **3.5 %** | [2.0, 5.8] |
| k ≤ 2 **and** closed **and** cheap | 21/376 | **5.6 %** | — |

Median edit count **k = 6**. The "cheap" operator set is O(\|A\|) at a site — substitute an atom, swap an
operator, wrap, drop a call argument, delete a statement. The "expressive" set is O(\|A\|²) or worse — build
a binary expression from two atoms, insert a guard, insert a statement, call an existing name with new
arguments.

**Factor 2 — reachability.** The candidate count the declared grammar offers at the real edit's own site
(the ceiling with perfect localisation):

| | median per site |
|---|---|
| Cheap operators | **510** |
| Expressive operators | **12,708,800** |

This is the whole story in two numbers: **the operators that make the grammar able to express real fixes are
the ones that multiply the branching factor by four orders of magnitude.** 306/376 tasks have ≤ 10³ cheap
candidates at the true site; only 167/376 have ≤ 10⁷ expressive ones.

**Factor 3 — soundness.** Not measured here; this tool runs no test. Every reachability figure above targets
the *gold* patch, which is a **lower bound** on difficulty (a different patch may pass the tests earlier), so
every P(found) below is a floor and every P(sound) is optimistically 1.

### The arithmetic, by plan

| Plan | P(x∈G) | P(found \| x∈G, T) | P_real | vs frontier |
|---|---|---|---|---|
| **A.** Zero-parameter enumeration, cheap grammar, perfect localisation, in-process scoring, T = 10⁶ candidates (≈1 s) | 0.093 | 0.60 (k ≤ 2 within 510² = 2.6·10⁵) | **5.6 %** | 11–18× behind |
| **B.** Zero-parameter, full grammar, T = 10⁹ (≈17 min) | 0.386 | 0.24 (k = 1 only; k = 2 costs 1.6·10¹⁴) | **9.3 %** | 7–11× behind |
| **C.** B + the whole repository's atoms (measured lift on 30 paired tasks: 4 flipped, 0 back) | ≈0.50 | ≈0.24 | **≈12 %** | 5–8× behind |
| **∞.** Zero-parameter at **any** budget | **0.386** (≈0.5 with repo atoms) | 1.0 | **38.6 %** | the structural ceiling |
| **D.** One model call as the proposer, local verifier decides | 1.0 (the grammar is Python) | the frontier's own | **60–99 %** | parity, at $0.39–4.88/task |

### What the frontier's numbers are actually worth

The comparison target is not one number, and the honest range is wide:

- SWE-bench Pro V2 (642 tasks): **99.4 %** for Claude Opus 5 on Scale's official board [3](https://llmlearner.com/rankings/swe-bench-pro-v2) [4](https://modelmenu.dev/best/coding/swe-bench-pro-v2-full) — but Scale's *own* standardized board with the mini-swe-agent harness shows 61.5 % and 59.1 % [5](https://www.honeyhive.ai/learn/swe-bench-pro). **A 38-point harness gap on the same benchmark.**
- 18 % of Opus 4.7's passes (25 % for Opus 4.6) on a reviewed sample came from `git log --all` / `git show <gold>` — the gold commit ships inside the container; Pro's verifiers accept wrong implementations 8.5 % of the time and reject correct ones 24 % of the time [30](https://venturebeat.com/technology/deepswe-blows-up-the-ai-coding-leaderboard-crowns-gpt-5-5-and-finds-claude-opus-exploiting-a-benchmark-loophole).
- Terminal-Bench 4.1: 71.2 % ± 2.9 (Copilot Fusion, $2.0k run); $1.72–$76 **per solved task** [18](https://www.morphllm.com/best-ai-coding-agents-2026) [21](https://capitalandcompute.net/blog/terminal-bench-4-1/).
- OSWorld 2.0: 44.33 % binary / 77.67 % partial on the official board [9](https://snorkel.ai/leaderboard/os-world-2-0/); vendor-reported 48.7 % / 81.8 % [10](https://presenc.ai/research/osworld-computer-use-leaderboard-2026).
- ARC-AGI-3: **0.37 %** for the best frontier model at release [15](https://arxiv.org/abs/2603.24621); GPT-6 Astra 62.7 % with the standard harness and **99.9 %** with a provider adapter, for $19–26k [16](https://arcprize.org/blog/astra). The paper's own control: Opus 4.6 scores 97.1 % on one environment with a hand-built harness and **0.0 %** on another [15](https://arxiv.org/abs/2603.24621).

**The frontier's headline numbers move by 30–40 points with the harness.** So the honest target for
"parity" is a *band* (60–80 % on a clean, leak-free, strict-verifier distribution), not 99.4 %.

### Verdict of the gate

**FAIL for every zero-parameter plan on code repair.** The ceiling is 38.6 % at infinite compute and 5.6–9.3 %
at any realistic budget, against a 60–80 % honest frontier band. The cause is measured, not argued: **61.4 %
of real fixes invent an atom that exists nowhere in the task, and 90.7 % need an operator that costs ~10⁷
candidates per site.** No plan rewrite moves that. This is the same class of error as Phase 11's — a
conditional accuracy quoted as an unconditional score — and it is now measured instead of assumed.

---

## 5. What we actually need from an AI model — exactly three functions

The brief is right that "we need an AI model" is not a plan. So here is the decomposition, with the
zero-parameter implementation and its *measured* ceiling next to the model implementation:

| # | Function | Zero-parameter implementation | Measured ceiling | Model implementation | Cost |
|---|---|---|---|---|---|
| 1 | **Propose the next edit** given state, goal and failure | Grammar enumeration localised by the failing test's execution trace, scored in-process against the failing assertion (the tree's own `grammar_closed_repair` idea, generalised from QuixBugs to real repos) | **3.5–5.6 %** of real fixes | One call to a frontier or small model | $0.39–4.88/task |
| 2 | **Invent an atom that exists nowhere in the task** | Impossible by construction | **0 %** of the 61.4 % that need it | Same call | included |
| 3 | **Compile a human sentence into a checkable goal** | Typed goal grammar + `log₂(class)` questions to the user (r30 measured the residual: 4 → 2 statements over three machines, one question left) | 1 question per bit | Same call | 1 question/bit |

Everything else is already zero-parameter and measured in this tree: the successor (copy + execute, r27), the
action vocabulary (a 47-second query over 437 programs, r29), dependency-correct memory (36/36), fail-closed
verification with witnesses at $0, and exact replay.

**The cheapest way to get functions 1–3 is not to train a model.** The frontier's own answer is a small
orchestrator plus a strong harness: an 8B orchestrator beats GPT-5 on HLE (37.1 % vs 35.1 %) at 2.5× the
efficiency [31](https://arxiv.org/pdf/2511.21689), and harness adaptation alone lets a small model recover
**89.7 %** of a frontier model's performance at **4 %** of the cost [32](https://arxiv.org/abs/2607.08938).
So: **one interface, two implementations, one verifier.** The zero-parameter proposer is the default and
costs $0; the model proposer is the fallback for the 91 % it cannot reach; the local verifier decides both.

### What instant learning actually buys — the honest accounting

The brief says instant learning is underused and may be able to "solve anything". The tree's own receipts
plus this round's math give the answer:

- **Coverage: 0.** The store-vs-empty ablation on repair is *identical* (`AUTONOMOUS_CAUSAL_SWE_..._V2`).
  A cache of verified plans cannot raise P(x∈G); it can only make a solved task cheaper the second time.
- **Cost and latency: 2–10×.** Expected cost per task on a stream with recurrence rate h is
  `(1−h)·c_search + h·c_replay`. The frontier re-derives every time, so their `c_replay = c_search`. At
  h = 0.5 we pay half; at h = 0.9 we pay a tenth. This is real, structural, and it compounds — and it is the
  axis where this project is already ahead.
- **Accuracy: ≈ +2 points.** The union of two proposers adds `(1−p_model)·p_search` ≈ 0.3 × 0.06 ≈ 1.8 %.
- **Where it *is* a coverage lever: interactive environments with a reward.** There the goal-identification
  problem becomes a *search* over goal predicates with the environment's own reward as the oracle — no user
  questions needed. That is the one place the tree's machinery (copy + execute, version spaces, STRIPS+ A*)
  is aimed and has never been run.

---

## 6. The plan, in the 5-step loop

**Question.** Do we need a model? Measured answer: for 61.4 % of real fixes, yes — one function (propose and
invent). For the rest of the system, no. And "match the frontier" is not one requirement: on cost, latency
and verification integrity this tree already does; on repair coverage it cannot without a proposer.

**Delete.** (a) The 462 capabilities, 234 engines and 693k lines that cannot prove they run — 8 of 2,174
modules can. Do **not** "wire the 58 dormant organs into the spine": that was mistake #4 (imports counted as
coverage). (b) Every stored benchmark fixture — replaced by the query. (c) Every task-specific template — the
grammar has no task name, and a test enforces it. (d) The world model, the stored repertoire, the stored goal
— all already deleted by r27/r29; finish the job by deleting the code that re-adds them.

**Simplify.** One loop, four parts, target ≤ 5k lines: **state key → goal predicate → proposer interface →
verifier**, plus a cache of verified plans keyed by (goal signature, state signature) used for *ordering,
never deleting* (r27: deleting cost one task in seven; ordering cost nothing).

**Accelerate.** (a) The measurement loop: 376 real tasks in 398 s, and the inner static measurement runs in
seconds per task. (b) The search: in-process scoring against the failing assertion at ~µs/candidate instead
of pytest at ~1 s — a 10⁶× lever, and the only thing that makes 10⁷ candidates affordable. (c) Localisation
by the failing test's execution trace.

**Automate.** The scorecard runs on every PR against repositories chosen *after* the design, so no round can
teach to it.

---

## 7. Where parity is real, where it is not, and where a zero-parameter system could win

| Axis | Ours (measured) | Frontier (published) | Verdict |
|---|---|---|---|
| Cost per verified task | **$0.00** | $1.72–$76 per solved task [21](https://capitalandcompute.net/blog/terminal-bench-4-1/) | **Ahead, structurally** |
| Latency on a verified op | µs–ms | seconds per step, minutes per task | **Ahead, inside scope** |
| Verification integrity | fail-closed, witness-carrying, re-runnable at $0 | LLM judges; 8.5 % false-accept on Pro verifiers [30](https://venturebeat.com/technology/deepswe-blows-up-the-ai-coding-leaderboard-crowns-gpt-5-5-and-finds-claude-opus-exploiting-a-benchmark-loophole) | **Ahead** |
| Dependency-correct memory | 36/36 (1.000) vs flat 0.333 | 0.03 / 0.01 mean across six systems | **Ahead, n = 36** |
| Real code repair | **5.6–9.3 %** (this round, 376 real fixes) | 60–99 % | **Behind 7–18×. Structural.** |
| Novel-environment interaction (ARC-AGI-3 class) | never run | 0.37 % at release; 62.7 % standard harness; 99.9 % with an adapter [15](https://arxiv.org/abs/2603.24621) [16](https://arcprize.org/blog/astra) | **Unmeasured — and the best available bet** |

The ARC-AGI-3 row is where the tree's own architecture is aimed and where the frontier's *standard-harness*
number is lowest. The best published harnesses do what this tree proposes — Tycho turns its observations into
an executable world model (`State`, `transition`, `render`, `outcome`) and plans through it
[arXiv 2607.28287](https://arxiv.org/abs/2607.28287), and the ARC Prize 2026 winner is a tool-using solver
harness — but both spend $400/game on model calls. A copy-and-execute search needs no world model at all
(r27). **That is a real, testable asymmetry, and it has never been measured here.**

---

## 8. What to do now, in order

1. **Done today.** The benchmark-as-a-query instrument, its self-check, 15 tests, and the measured gate on
   376 real fixes. This is the thing that makes every later round fast and non-circular.
2. **Add the validator to the query** (fail-to-pass + pass-to-pass + gold/no-op controls, as
   [swe-task-forge](https://github.com/archieQa/swe-task-forge) and [SWE-gen](https://github.com/abundant-ai/SWE-gen)
   do). This turns *coverage* into a *score* and measures factor 3. ≈1 day. It is the only remaining piece of
   a 10-minute non-circular scorecard.
3. **Run the one axis where zero-parameter could beat the frontier's standard harness**: ARC-AGI-3-style
   interactive environments. `arcengine` 0.9.3 and `arc-agi` 0.9.10 are on PyPI (numpy/pydantic/flask); the 25
   official public environments are served by ARC's API and need a key, and community environment files exist
   in a public repo — **verify availability before claiming the experiment is possible**. If the environments
   can be run locally, the tree's copy+execute search with goal-predicate search over the reward is a
   zero-parameter entry in a field whose standard-harness leader is at 62.7 %.
4. **Build the proposer interface with the zero-parameter implementation first**, localised by the failing
   test's trace and scored in-process. Expect **3.5–5.6 %** on the query. That number is the honest floor and
   the baseline the model proposer must beat.
5. **Add the model proposer behind the same interface — one call, local verifier decides.** This is the only
   path to parity on repair, and the only place a model is needed. Measure cost per solved task against the
   published $1.72–$76.
6. **Delete what the scorecard shows is dead**, starting with the 693k lines that cannot prove they run.

---

## 9. What this round does not claim

- Not that any fix was repaired. This tool runs no test; it measures the size of the space a solver must cross.
- Not that the frontier's 99.4 % is the comparison target. It is a vendor-harness number with documented
  leakage; the honest band is 60–80 %.
- Not that 376 tasks is a benchmark. It is a *sample of real fixes* with a real distribution of edit kinds;
  the numbers are stable to ±5 points at 95 % confidence on coverage, and the k distribution is a property of
  these ten repositories.
- Not that whole-repository atoms lift coverage to 60 %: that is n = 30, paired, 4 tasks flipped and 0 back.
- Not that a zero-parameter system cannot be ahead of the frontier. It is ahead on four measured axes today,
  and the interactive-environment axis is open.

---

## 10. Reproduction

```bash
# the full measurement (376 tasks, 10 repositories, ~400 s including clones)
python3 canonical/tools/the_benchmark_is_a_query_v1.py \
    --receipt canonical/verification/THE_BENCHMARK_IS_A_QUERY_20261203_V1.json

# the paired whole-repository-atom sample (30 tasks, ~40 s)
python3 canonical/tools/the_benchmark_is_a_query_v1.py --max-tasks 3 --whole-repo-sample 3 \
    --receipt canonical/verification/THE_BENCHMARK_IS_A_QUERY_WHOLE_REPO_SAMPLE_20261203_V1.json

# the instrument's own arithmetic (no network, 15 tests)
python3 -m unittest canonical.tests.test_the_benchmark_is_a_query_v1
```

Network: one shallow clone per repository at mining time, none during analysis. Model calls 0, stored
parameters 0, tests executed 0.

---

*The best part is no part — and the fastest part is the one you did not have to build. A benchmark you can
query cannot be taught to, cannot go stale, and cannot be stolen. A plan whose math you measure cannot fool
you. This round measured, and the answer is: the zero-parameter path is a cost, latency and verification
play, not a coverage play, and the one place it could still win is the place nobody here has run.*
