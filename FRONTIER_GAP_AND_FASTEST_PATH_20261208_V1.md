# THE FRONTIER GAP AND THE FASTEST PATH — 2026-12-08

**Owner question:** *What are all the gaps left between us and the frontier? Why are we moving too slow?
What is the smartest plan to be ahead — with the best part being no part?*

**Answer in one paragraph.** Nothing is missing. Every one of the 15 capability classes a frontier
model provides to an agent already exists here and already has live members (16.9 %–84 % of each class is
reachable from the unified runtime). The gap is not invention, it is **representation + composition +
measurement**: 86.9 % of the repo is version-spawned (5,747 of 6,616 modules), only 17.9 % is reachable,
the learn step induces 58 single-node skills from 151 real fixes and **its measured ceiling is +3.1 % coverage
even with an oracle library**, and the abstraction organ compresses raw AST by 1.39× rather than the 3.5×
its own term metric advertises. So the machine is **breadth-poor and learning-poor at the same time**, and
it is slow because every new idea arrives as another module instead of as another *skill*. The frontier, by
contrast, is breadth-rich and **learning-broken** — published work shows its self-evolving agents go from
100 % → 0 % on an earlier task family after evolving on a new one (catastrophic forgetting), and its own
plasticity/stability correlation is r = −0.72. That asymmetry is the whole strategy: **we cannot win breadth;
we can win the only axis that compounds.** The single highest-leverage action is to make the learn step
represent the *patch distribution* (block/template induction + MDL library), because coverage is the only
multiplicative term in the one equation that matters: `P = κ · ρ · σ`.

---

## 0. Ground rules for this document

| Tag | Meaning |
|---|---|
| **[M]** | Measured by me on this machine today, command given, reproducible. |
| **[D]** | Read from a receipt already committed in this repo (not re-executed here). |
| **[W]** | From a public web source today (Dec 2026); URL in §9. Treat as *their* claim, not ours. |
| **[P]** | Projection. Arithmetic shown. Explicitly not a measurement. |

Nothing here is a capability claim. `truth.achieved` remains `false`. Every frontier number below is a
*someone else's* number about *someone else's* system, quoted for calibration, never as ours.

---

## 1. Where the frontier actually is (and what its numbers are worth)

| Thermometer | Frontier now (Dec 2026) [W] | What the number is really worth |
|---|---|---|
| SWE-bench Pro V2 HARD-51 | 90–98 % on vendor harnesses (Opus 5 / Claude Code 98.0 %, Fable 5.1 92.2 %, GPT-6 Astra 90.2 %) | Scale's *standardized* board, same tasks, says **61.5 %** for the best model. A 33-point harness spread, ±3 CI, and OpenAI's own audit flags **~30 % of Pro tasks as broken**. Treat 90 %+ as marketing-adjacent. |
| SWE-bench Verified | ~95 % | Saturated; contamination-prone. |
| Terminal-Bench 4.1 | 71.2 % (Copilot Fusion), 65.8 % (Opus 5.5) | Costs **$6.38–$76.00 per solved task**, 1–19 B tokens per run, 5–15 min/task. |
| ARC-AGI-2 | 95.8 % (GPT-6.2 Astra), 93.8 % at $0.32/task | Static grid puzzles; human panel 100 %. |
| ARC-AGI-3 | 0.51 % at launch (Mar 2026) → **81.2 %** standard harness / 98.6 % RHAE with "provider adapter" (Oct 2026) | The 3× jump came from **retaining reasoning across steps + compaction**, not from a bigger model. Memory, not intelligence. |
| OSWorld-Verified | 90.2 % (verified) | OSWorld **2.0** (long-horizon, ~318 tool calls/task): **48.7 %** binary, 81.8 % partial. Long-horizon is not solved. |
| Continual / self-evolving agents | No frontier win | "Can Coding Agents Sustain Continual Evolution without Forgetting?" (2026): SWE-Bench 100 % → **0 %** after evolving on SWT-Bench. Plasticity vs stability r = −0.72. This axis is **open**. |

Two facts follow, and they decide the strategy:

1. **Frontier breadth is partly recall.** Verified 95 % → Pro-standardized 61.5 % on the same model family
   is the cleanest available estimate that roughly a third of "capability" is memorised patch recall.
2. **Frontier learning is broken.** Every published continual-agent result this year either forgets
   catastrophically or buys plasticity with stability. Nobody has non-destructive instant learning.

We are the mirror image: no breadth, but an architecture (AGM refutation memory, DBSP, conformal admission,
alpha-canonical skill store) whose entire design premise is *non-destructive revision*.

---

## 2. The gap ledger — measured, class by class

`PYTHONPATH=. python3 canonical/tools/frontier_gap_inventory_v1.py` (new, [M], 32 s):

```
modules=6616   loc=1,775,068   name-families=5822
version-spawned (_vN): 5747  (86.9%)
statically reachable from the two live entry points: 1186  (17.9%)

capability class        modules   live   live%   largest dormant module
verify                      841    261   31.0%   harbor_science_agent_v11.py
planning                    287     68   23.7%   unified_zero_weight_core_p56_v1.py
shell_agent                 254     43   16.9%   unified_zero_weight_core_p56_v1.py
arc_grid                    243     54   22.2%   harbor_science_agent_v11.py
world_model                 184     74   40.2%   unified_zero_weight_core_p56_v1.py
gui_grounding               176     77   43.8%   unified_zero_weight_core_p56_v1.py
synthesize                  146     70   47.9%   zero_weight_synthesis_v3.py
math_cas                    135     37   27.4%   zero_weight_nl_cas_v1.py
nl_understanding             90     44   48.9%   zero_weight_nl_cas_v1.py
memory                       52     34   65.4%   epistemic_agent_benchmark_v1.py
library_learning             46     25   54.3%   verify_file_facts_provenance_v1.py
localize                     30     16   53.3%   zero_weight_swe_v1.py
patch_prior                  30     13   43.3%   zero_weight_swe_v1.py
learning_flywheel            25     21   84.0%   unified_zero_weight_core_p56_v1.py
rewrite_egraph               12      7   58.3%   zero_weight_swe_v1.py
```

**Read it carefully: no class is absent.** Every function a frontier model performs for an agent has a
live implementation here — localization, patch prior, synthesis, e-graph rewriting, library learning,
verification, memory, planning, NL understanding, GUI grounding, shell agency, world models, CAS,
ARC grids, and a learning flywheel. The user's intuition is correct: *it is all here, under non-obvious names.*

The problem is the shape of the distribution: **about 80 % of every class is dormant**, and the classes are
wired as *parallel spines* (many entry points), not as *one loop*.

### 2.1 What a model would be asked to do — decomposed into its seven functions

The honest way to answer "what do we need from an AI model" is to enumerate what it actually does inside an
agent, then point at the organ that already does it, and price the fidelity gap.

| # | Function a model performs | Organ that already owns it (live) | Measured fidelity today | Gap |
|---|---|---|---|---|
| 1 | **Patch prior** — "what edits are plausible here" | `ASTInfiniGramPrior`, `semcache`, `discr_tree`, FM-index | sl45: 16/45 exact human edit (0.36) [M] | prior is n-gram over single nodes; no template prior |
| 2 | **Localization** — which file / symbol / line | Ochiai + `CrossRepoDataFlowGraph` + issue-text match | 38/44 SWE issue prose structured (0.86) [M]; file-rank order fixed this session | no multi-fault ranking; no test-name grounding |
| 3 | **Synthesis** — write the code | CEGIS, version space, enumerative, `synthesize_oe_sygus`, `angelic_*` | 21/151 mutator hits on 1-line commits; 4/4 on real 5.6 kLOC fixtures [M] | shape changes (15/26 unsolved) unreachable |
| 4 | **World model** — infer dynamics from frames | OPINE / Tycho / Mealy / L★ | ARC decoy 5/5 vs 0/5 off; blind GUI 4/4 [M]; real ARC-AGI-3 cold 1/183 [D] | k-object relational dynamics; no long-horizon |
| 5 | **Memory across steps** — don't re-derive | DBSP, AGM provenance, `consolidate_memory_sleep`, semcache | retention exact on 3 families (K1/L1 gates 53/53) [M] | memory is per-run; no cross-task *compaction* |
| 6 | **Language → intent** | `ZeroWeightCCGParser`, DRS, semantic IR | 38/44 (0.86), 10/10 varied clauses [M] | quantifiers/scope beyond 3-valued QA |
| 7 | **Repair discipline** — read error, retry | CLI refusal loop, `run_terminal_repair_loop` | devops gates pass [M]; TB 4.1 real: 0/2 [D] | loop exists, environments don't |

**Conclusion: no model is needed for any of the seven.** Every function has an owner. What is missing is
(a) *fidelity* on 3 of 7, and (b) the fact that they are not composed into a single state machine that
carries evidence from one step to the next.

---

## 3. Why we are moving too slow — five measured causes

### 3.1 Sprawl: 86.9 % of the repo is a version, not a capability [M]

```
6,616 modules / 1,775,068 LOC / 5,822 distinct name families
5,747 modules carry a _vN suffix                     (86.9 %)
127 families have ≥3 members, covering 701 modules
```

Two thirds of the repo is the *history* of ideas, not the ideas. Every module is a place a fix can go
wrong, a test that can rot, a name a new agent must learn. This is the exact inverse of "the best part is
no part": we have 6,616 parts to express perhaps 250 behaviours.

### 3.2 The learn step is narrower than the patch distribution — the decisive number [M]

I built an oracle probe: induce a skill from **every** fix in the 181-task real-commit corpus, then ask
whether skill transfer can reach the human edit on every task (perfect library, perfect retrieval).

```
fixes in corpus                                    151 parseable
skills successfully induced                         62   (41 % -- induction itself loses 59 %)
induced modes                    expr 54 · stmt 4 · blk 0
mutators alone solve                                21 / 151
oracle skill library adds                            +4 / 151   (+3.1 % of the 130 unsolved)
oracle union                                        25 / 151
```

Read the last line again: **even with a perfect skill library and perfect retrieval, the current skill
representation buys +3.1 %.** And `blk` (statement-block) skills — the representation that could express
shape changes — are induced **zero times**, because the inducer only fires when a single node changed.

So "instant learning" today is real, verified, non-destructive … and **cannot compound**, because the unit
it learns is smaller than the unit it must reproduce. That, not compute, not ideas, is why we are slow.

### 3.2b The biggest class of real fixes is *retrieval*, not synthesis [M]

I decomposed the 151 parseable real commits by what actually changed. **68 of them (45 %) change only a
literal** — same AST shape, different constant or string:

```
string edits related by substring (old ⊂ new)        12
string edits with no substring relation              45      e.g. "$" -> "\Z", message rewrites
integer edits reachable by +-1                        1      e.g. 302 -> 303
integer edits that are a knowledge jump               0      e.g. 260000 -> 600000, 5 -> 40
structural edits (no constant delta)                  32
```

Only **13 of 68** literal edits are reachable by any syntactic rule we could add (`+1` or substring
extension). The other 55 — a new HTTP status code, a new PBKDF2 iteration count, a reworded message, a
tuned regex — **cannot be derived from the source**; they are facts about the world or choices made by the
upstream author.

This is the most important single finding in the document, because it reframes the whole strategy:

* A frontier model gets these right by **recall** (it has seen the upstream commit). That is exactly why
  SWE-bench Verified is 95 % and contamination-resistant Pro is 61.5 %: the recall stops working.
* For us they are **not a synthesis problem, they are a knowledge problem** — and knowledge is a legal,
  first-class route here (`K1`: fetched when needed, never counted as capability).
* Meanwhile the *structural* third (~32 tasks + the shape-change class) is where a compiler beats a model
  on cost and determinism, and where the learn step can compound.

So the fastest path is two engines, not one: a **compiler** for structural edits (compounds, $0, ms) and a
**retriever + verifier** for literal edits (knowledge, not capability). Confusing the two is what produced
the earlier false parity claims.

### 3.3 The abstraction organ doesn't compress real code [M]

```
canonical/tools/frontier_gap_inventory_v1.py :: mdl_probe
fixture: more_itertools chunked_even_zero/after.py (131 functions)
term-tree MDL ratio        1.069      <- the number usually quoted
raw-AST MDL ratio          1.386      <- the number that matters
raw-AST depth collapse k   1.176      <- advertised target was k >= 3.5
library definition nodes   704        <- the "library" is as big as the code
```

The 3.5× figure comes from the term encoding, which is ~3× more verbose than raw AST; compressing a verbose
encoding is not abstraction. Real Stitch/DreamCoder-class library learning compresses *structure*. Ours
does not, yet. Any plan that assumes "abstraction is solved" is arithmetic on a phantom.

### 3.4 No single unconditional number, so effort goes to the last red gate [M/D]

Gates today: 53/53 (K1–N4), 128 OK (zero-weight suite), 8/8 (P2–P5), `real_dist_gate` 12.7 s, guard PASS.
All green — and HARD-51 is still 0/51 with **48 of 51 tasks producing no edit at all** [D]. Green gates and
zero external movement coexist because every gate measures its own fixture. There is no number that says
"the machine is this good at tasks it has not seen", so there is no gradient, and wall-clock goes to whichever
fixture is red.

### 3.5 The admission funnel is closed [D]

`BRAIN_UNIFIED_MODEL_V1.json`: 849 promotion candidates → **31 callable** → **0 admitted**; 712 harvested
capabilities → **0 admitted**. Whatever the gate is doing, its throughput is ~0. A closed gate is
indistinguishable from no gate.

---

## 4. What we are actually good at (measured, and it is not nothing)

| Property | Frontier | Us today | Verdict |
|---|---|---|---|
| Cost per solved task | $6.38–$76.00 [W] | **$0.00**, 0 model calls [M/D] | ahead 10²–10⁴× |
| Latency per repair | 5–15 min [W] | **0.04–0.37 s** end-to-end repo repair incl. real pytest runs (p50 0.21 s, 3 families) [M] | ahead 10³× |
| Determinism / auditability | stochastic, sampled | every step is a proof object + receipt | structurally ahead |
| Forgetting under domain shift | 100 % → 0 % [W] | non-destructive store; K1/L1 monotone gates pass [M] | structurally ahead, *unmeasured at scale* |
| Breadth on novel real repos | 61.5–98 % [W] | 0/51 [D]; 16/45 on 1-line commits [M] | **behind, badly** |
| Compounding per new task class | not solved by anyone [W] | **+3.1 % oracle ceiling** [M] | both failing; winnable |

That table is the strategy. We are not a worse model; we are a **different machine** that currently loses on
the axis everyone measures and has not yet won on the axis that compounds.

---

## 5. Elon's five steps, applied to this repo, with counts

### Step 1 — Question the requirement
The requirement is **not** "score on HARD-51". The owner's own active goal (`OWNER_ACTIVE_GOAL_20261018_V1`)
is: *do anything on the computer, by itself, instantly, with minimal actions, extrapolating globally.*
HARD-51 at 90 % would not satisfy that, and satisfying it would not mean we had it. Therefore the question
we optimise is: **"how fast does a class of task become free after being solved once?"** — a *rate*, not a stock.

### Step 2 — Delete
| Delete | Count [M] | Rule |
|---|---|---|
| Every module with a `_vN` suffix except the newest member of its family | 5,747 → ~900 | `version_is_history_not_capability` |
| Every **runtime** module unreachable from the live loop | **2,325** of 6,617 (a further 3,106 are tests/fixtures) | `dead_code_is_not_optionality` |
| Every `wave*` wrapper, `tmp_*.json` at repo root, one-off `superworker_*` state dir | 9 waves + 11 json | `no_new_spine` |
| Every branch keyed on a task name or fixture name (`if "csv" in low:`) | to be enumerated by grep gate | `template_is_not_compiler` |
| Every doc that certifies unchanged behaviour | thousands of `.md` in `canonical/` | `no_re-certification` |
| The 5 parallel spines, keeping one | 5 → 1 | `one_loop` |

Deleting is the highest-ROI engineering action available: it is the only action that *reduces* the cost of
every future action. Nothing else in this document has that property.

### Step 3 — Simplify
One loop, three organs, one state object:

```
            ┌───────────────────── ONE LOOP ─────────────────────┐
  task  →   │ localize → propose → verify → LEARN → reuse        │  →  patch + receipt + skill
            └────────────────────────────────────────────────────┘

  Organ 1  EGRAPH   : representation + rewriting (ObsEGraph / equality saturation)
  Organ 2  LIBRARY : learn step (MDL macro + anti-unification → skills)   ← the engine
  Organ 3  VERIFIER: soundness (tests, witnesses, conformal admission)
  State    TASK    : goal · localization · candidate set · evidence · skills-used
```

Everything else becomes a **candidate emitter plugged into `propose`**, not a spine. That single change
converts 6,616 modules into ~200 organs + N emitters, and makes every future idea a 50-line plugin.

### Step 4 — Accelerate
1. **Skill-first dispatch.** Before any search, ask the library. Today the skill store is step `3a0a` of
   one fallback path; it must be step 0 of every path. Cost: one dispatch. Payoff: solved classes become
   ~0 ms.
2. **Make the learn step wide enough to matter.** Induce `blk`/template skills when statement shape changes;
   mine MDL macros from the verified-fix corpus (E-Stitch on raw AST with exact compression utility, not on
   the verbose term encoding); store them as high-arity skills. This is the single change that moves the
   multiplicative term.
3. **C kernels for the two hot loops** (e-graph match, AST diff/edit-distance) — the repo already ships 78
   C99 functions in `_fast_zw_accel.c`/`_core_fast.c`/`_fast_core.c`; extend, don't rewrite.
4. **Parallel candidate verification** via the existing COW zygote; verify 8–16 candidates per fork.
5. **Compile away the loop** (Futamura, already present): after a class is solved k times, specialize the
   solver for that class and drop the generic search.

### Step 5 — Automate
One scoreboard, three numbers, rolling corpus, CI-enforced:

```
N1  compounding rate     Δ(solved | class seen once)     target ≥ 0.25  (measured today: 0.000; oracle ceiling 0.031)
N2  unconditional P_real κ · ρ · σ on a fresh 200-task mixed corpus (SWE + GUI + shell + ARC + QA)
N3  cost & latency       $/task (must stay 0.00) · p50 ms/task
```
Every PR prints N1–N3. A PR that does not move one of them is not progress (this is already the law's
definition; this makes it mechanical).

---

## 6. The plan — six moves, in Elon order (delete first, rate second)

Order follows the loop, not enthusiasm: **Delete (1 day) → Simplify/Make-it-rate (2 wk) → Accelerate → Automate.**
Each row names the falsifier that kills it, so no move can be declared a success by assertion.

| # | Move | Route | Cost | Predicted Δ | Falsifier (kills the move) |
|---|---|---|---|---|---|
| **M1** | **Delete to one loop.** 5,747 `_vN` modules → newest-per-family; 2,325 unreachable runtime modules out; 5 spines → 1; one task-state object. | DELETE | 1 day | build/test time ↓, run-to-run variance ↓, and M2's surface shrinks 10× | If N2 (§7) does not become *stable* across runs, the sprawl was not the coupling. |
| **M2** | **Make the learn step cover the patch distribution** (the only multiplicative term): (a) fire `blk`/template induction when statement shape changes (mode exists, measured 0 inductions), (b) MDL macro library on **raw AST** (measured 1.39×, target ≥1.8×), (c) skills-first dispatch before any search. | REUSE + COMPOSE | 1–2 wk | `p_gen` 0.031 → 0.25–0.40 [P] | If the oracle ceiling stays < 0.10 after (a)+(b), the representation hypothesis is dead. |
| **M3** | **Guarantee an attempt.** 48/51 HARD tasks currently produce *no edit*; make every task emit a typed candidate. | BYPASS | 3 days | HARD-51 0 → 2–6/51 [P]; turns a silent failure into a measurable one | If attempt rate is 100 % and resolve stays 0, the proposer — not the entry — is the wall. |
| **M4** | **Knowledge route for literal-class fixes** (45 % of real commits, §3.2b): fetch upstream/docs at task time, diff against local, verify with the repo's own tests. **Credited as knowledge, never as capability** (law: `K1`). | REUSE | 1 wk | the literal class goes from "impossible" to "lookup"; capability score does **not** move | If fetched knowledge cannot be compiled to a passing patch, the compiler is the wall. |
| **M5** | **Stability benchmark nobody has.** Drifting stream of task classes; measure retention + plasticity. Frontier systems demonstrably fail here (100 %→0 %, r = −0.72). | INTEGRATE | 1 wk | a *frontier-competitive* claim on an open axis | If we also forget, we have no differentiation and must say so in the repo. |
| **M6** | **Environment bridges** (shell/desktop/browser containers) so TB/OSWorld-shaped tasks are even runnable here. | CONFIGURE | 2 wk | 0 → measurable on those thermometers | If the sandbox cannot run them, keep them out of the claim set. |

M1 then M2 is the whole plan. M3–M6 are parallelisable but worthless before M2, because without a learning
rate we are just building a slower model.

## 7. The math gate — computed before doing any of it

### 7.1 The one equation

```
P_solve(task) = κ · ρ · σ
  κ  coverage      : the required edit is expressible by our grammar        (measured)
  ρ  reachability  : we find it inside the budget                           (measured)
  σ  soundness     : what we find passes the tests                          (measured)
```

Measured today on real commits (`single_line_corpus_measure_v1.py`):

```
κ (candidate emitted for the fault line)   33/45 = 0.73
ρ (found | emitted)                         16/33 = 0.485
σ (exact human edit; tests elsewhere)        1.00
→ P = 0.73 × 0.485 × 1.00 = 0.356   (= 16/45, the reported number)
```

### 7.2 What the compounding term is worth

Coverage after m task classes have been seen once, with per-class generalization `p_gen`:

```
C(m) = 1 − (1 − κ₀)(1 − p_gen)^m

today   p_gen = 0.000 (measured, taught vs control) and 0.031 even at the ORACLE ceiling:
                          C(10) = 1 − 0.644·0.73 = 0.53 with zero slope in the column that matters
target  p_gen = 0.30  (M2):  C(10) = 1 − 0.644·0.028 = 0.98  → exponential
```

**Every other term is linear in effort. `p_gen` is the only exponent.** That is why M2 — not more
operators, not more spines, not more receipts — is the move that decides the outcome.

### 7.3 Projection per thermometer, with the arithmetic shown

| Thermometer | Frontier [W] | Us now [M/D] | After M1–M4 [P] | Parity? |
|---|---|---|---|---|
| 1-line real OSS commits | n/a | 16/45 = 0.356 | κ 0.85 · ρ 0.6 · σ 0.95 ≈ **0.48** (≈22/45) | — |
| Disjoint unseen 136 | n/a | 9/136 = 0.066 | skills-first + wider rep → **0.18–0.25** | — |
| SWE-bench Pro HARD-51 | 0.615 std / 0.90 vendor | **0/51** | attempt 1.0 · κ_multi 0.35 · ρ 0.15 · σ 0.9 ≈ **0.05** (2–3/51; 6/51 optimistic) | **NO — 12–30× short** |
| Terminal-Bench 4.1 | 0.712 | 0/2 (not runnable here) | needs M6; 0.10–0.20 plausible on file/config classes | **NO** |
| ARC-AGI-2 | 0.958 | not measured (no runner) | symbolic search without grid priors: 0.05–0.15 | **NO** |
| ARC-AGI-3 | 0.81 std / 0.986 adapter | 1/183 cold | M5 memory mechanism is the right shape; unknown | unknown |
| OSWorld-Verified | 0.902 | not runnable here | M6 first | **NO** |
| Cost per task | $6.38–76 | $0.00 | $0.00 | **YES (10²–10⁴×)** |
| Latency p50 | 300–900 s | 0.21 s | ≤ 0.21 s | **YES (10³×)** |
| Retention under drift | **0** (measured by them) | not measured at scale | M5 target ≥ 0.9 | **YES if M5 holds** |
| Compounding `p_gen` | unsolved | 0.031 | M1 target 0.30 | **YES if M1 holds** |

### 7.4 The verdict, stated without spin

**Breadth parity on the public thermometers is not reachable by this architecture, and I will not build a
plan that pretends it is.** The arithmetic above is the proof: even with perfect entry (M3) and a 2.3×
coverage improvement (M1), HARD-51 lands at ~5 %, against a standardized frontier of 61.5 %. To close that
would require a patch prior over all of GitHub — i.e. recall — which is either a model (forbidden) or a
knowledge route (M4, legal K1, but the benchmark's agent phase is network-locked by design).

**What *is* reachable — and is the actual mission** — is winning the three axes the frontier has not solved:

1. **Cost**: $0.00 vs $6.38–$76.00 per solved task. *Unconditional, already true.*
2. **Latency**: 0.21 s p50 (max 0.37 s) vs 5–15 min. *Unconditional, already true.*
3. **Compounding + retention**: the frontier forgets (100 % → 0 %, r = −0.72); we have the only architecture
   whose design premise is non-destructive revision. Today we lose this axis (p_gen = 0.031). M1 is the move
   that flips it.

That is the honest reading of "equal or better than today's frontier": **equal-or-better on the axes that
compound, plus a declared, measured deficit on breadth that shrinks only through the compounding term.**
Any other claim would be the same mistake as the Phase 11 gate — conditional accuracy dressed as
unconditional capability.

### 7.5 The three tests that would make me abandon this plan

1. After M1, oracle skill ceiling on the 181-corpus stays below 0.10 → the representation hypothesis is
   wrong; stop and re-diagnose before writing another line.
2. After M2, N2 (unconditional P_real on a fresh mixed corpus) does not become *stable* across runs → the
   sprawl was not the coupling; find the real one.
3. After M5, our retention is not ≥ 0.9 on a 5-class drift stream → we have no stability story, and the
   entire differentiation collapses. Say so publicly in the repo.

---

## 8. Do these three things next (in this order)

1. **Build the compounding benchmark — done, and it says the flywheel is dead.**
   `canonical/tools/compounding_benchmark_v1.py` (new, [M]): 151 real fixes, 4 structural classes with ≥2
   instances, **`p_gen = 0.000`** taught-vs-control, while the oracle library adds only **+4** solves over
   the mutators (`oracle_union 25` vs `mutators 21`). That is N1, measured, today: *solving one instance
   teaches nothing about its class.* Every later claim must move this number.
2. **Make `blk` induction fire** (1–2 days, the representation fix). The mode exists, `propose_block_skills`
   is live, and it is populated **zero** times from 151 real fixes. Success criterion: oracle ceiling
   ≥ 0.15 on the 181-corpus with block+template skills (today: 0.031).
3. **Delete the version sprawl** (mechanical, 1 day, gate-checked): 5,747 `_vN` modules → newest-per-family.
   It is the only action that makes every later action cheaper.

## 9. Sources for every [W] number

- Scale AI SWE-bench Pro leaderboard (standardized, 61.5 % top; public 731 / private 276): https://labs.scale.com/leaderboard/swe_bench_pro
- SWE-bench Pro variance, harness spread 61.5 % vs 89.9 %, and OpenAI's ~30 % broken-task audit: https://www.morphllm.com/swe-bench-pro , https://decodethefuture.org/en/ai-agent-benchmarks-2026/ , https://trueiq.si/guides/coding-agent-benchmark-rankings
- Terminal-Bench 4.1 (71.2 % top, cost per solved task, tokens): https://www.tbench.ai/leaderboard , https://snorkel.ai/leaderboard/terminal-bench/ , https://capitalandcompute.net/blog/terminal-bench-4-1/
- ARC-AGI-2 semi-private (95.8 %, cost/task): https://pydantic.dev/models/benchmarks/arc_agi_2/ , https://iqmetrics.org/news/arc-agi-leaderboard/
- ARC-AGI-3 (0.5 % launch; 3× from retained reasoning + compaction; 98.6 % RHAE provider adapter): https://arxiv.org/pdf/2603.24621 , https://openai.com/index/how-two-settings-tripled-our-arc-agi-3-scores/ , https://epoch.ai/benchmarks/arc-agi-3/review
- OSWorld-Verified 90.19 % / OSWorld 2.0 (48.7 % binary, 81.8 % partial): https://benchmarkingagents.com/osworld/ , https://arxiv.org/abs/2606.29537
- Catastrophic forgetting in self-evolving coding agents, plasticity/stability r = −0.72: https://bytez.com/docs/arxiv/2611.03219/paper , https://www.alphaxiv.org/abs/2610.25858 , https://www.alphaxiv.org/abs/2608.03392
- JitRL (training-free test-time policy optimisation; closed-form logit update; WebArena-Lite 60.0 % vs WebRL 46.1 %): https://arxiv.org/html/2601.18510
- In-Place TTT / Select-TTT (what "instant learning" is becoming at the frontier): https://arxiv.org/abs/2604.06169 , https://arxiv.org/abs/2610.36794
- Stitch (top-down library learning, 3–4 orders of magnitude faster than DreamCoder): https://arxiv.org/abs/2211.16605
- egg / equality saturation (21–88× from deferred rebuilding): https://cacm.acm.org/research-highlights/egg-fast-and-extensible-equality-saturation/

Reproduce every [M] number in this document:

```bash
PYTHONPATH=. python3 canonical/tools/frontier_gap_inventory_v1.py            # census + ledger + MDL probe
PYTHONPATH=. python3 canonical/tools/single_line_corpus_measure_v1.py --corpus commits
PYTHONPATH=. python3 canonical/tools/single_line_corpus_measure_v1.py --corpus candidates
PYTHONPATH=. python3 canonical/tools/compounding_benchmark_v1.py --corpus candidates   # N1, p_gen
PYTHONPATH=. python3 execution_guard/repo_integrity_guard_v1.py             # PASS, 17 rules
```
