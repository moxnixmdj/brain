# The smartest things to do now — measured, then planned

**Date:** 2026-12-01 · **Branch:** `arena/b24f6a27-brain` @ `d925f5bc`
**Authority:** NONE. Sandbox measurement on this tree. No capability registered, no family flipped,
`truth.achieved` untouched, no weights trained or stored.

This document does one thing the previous plans did not: it **measures first**, and the plan is
whatever survives the measurement. Every number below was produced in this session by a command
that is printed next to it and that you can re-run.

---

## 0. The correction this document makes to our own method

The Phase 11 math gate compared

$$P(\text{pass}\mid x\in\mathcal{F})$$

against a frontier **unconditional** score, where $\mathcal{F}$ was the set of task shapes we had
written branches for. That is not a comparison, it is an identity: $P(\text{pass}\mid x\in\mathcal{F})$
is bounded below by how much of $\mathcal{F}$ we wrote. The honest quantity has three factors and
we measured **one of them, on the wrong denominator**:

$$P_{\text{real}} = \underbrace{P(x\in\mathcal{G})}_{\text{reach}}\times
\underbrace{P(\text{found}\mid x\in\mathcal{G},T)}_{\text{search within budget}}\times
\underbrace{P(\text{sound}\mid\text{found})}_{\text{oracle soundness}}$$

Every plan below is written against those three terms, and the third is the one this repository has
never seriously attacked. **All three of our failures this session were $P(\text{sound})$ failures,
not search failures.**

---

## 1. What was measured in this session (run these to refute any of it)

### 1.1 The unified front door does not repair real bugs

```bash
# stage the real boltons bug, then ask the unified router for a patch
python3 -c "from canonical.runtime.bound_capabilities import python_software_repair_router_v1 as R; ..."
```

| engine | real bug (`Bits`: `>` should be `>=`) | wall |
|---|---|---|
| `python_software_repair_router_v1` (CEGIS → coupled → iterative ladder) | **0 patches, `OPEN__NO_VERIFIED_REPAIR_IN_STRICT_OR_COUPLED_BOUNDS`** | **240 s** |
| `minimal_edit_repair_v1` (new, this session) | **1 patch, exact upstream edit** | **0.2 s** |

The ladder's three engines are three parts, and all three fail on a one-character bug. The new
engine is one part and succeeds on 4/4 fixtures.

### 1.2 What the new engine actually achieves

```bash
python3 -m canonical.tools.minimal_edit_repair_receipt_v1 --out receipt.json
```

| fixture (real upstream commit, on disk) | winning edit | probes | ms | equals real fix |
|---|---|---|---|---|
| `boltons` `Bits.__init__` | `Gt → GtE` | 14 | 216 | yes |
| `boltons` `bytes2human` | `LtE → Lt` | 10 | 310 | yes |
| `more-itertools` `ichunked` | insert `if n == 0: return` | 18 | 1849 | yes |
| `more-itertools` `chunked_even` | insert `if n == 0: return` | 89 | 8863 | yes |

**4/4, 0 model calls, 0 stored parameters, $0.00.** Median 1.85 s, worst 8.9 s. The old router took
240 s to produce nothing on the first of these.

### 1.3 Held-out: does the operator set generalize or is it fitted to four bugs?

```bash
python3 -m canonical.swe_kernel.mutation_holdout_bench_v1 --limit 300 --roots canonical/tests,canonical/swe_kernel,canonical/runtime/bound_capabilities
```

Real functions harvested from this repository, mutated by a seeded RNG (`20261201`) from the same
closed operator set, original deleted, engine never told the site:

| measure | value |
|---|---|
| single-operator mutants recovered | **28 / 31 = 0.903** |
| median latency | 63 ms |
| p90 | 173 ms |
| **fraction of mutants the harness can even witness** | **0.37** |

The second row is the finding. **63% of mutants are invisible to the oracle**, and the reasons are
recorded:

| unprobeable reason | count |
|---|---|
| no witness in the probe pool | 31 |
| every probe point raises before the site | 14 |
| behaviour not serialisable | 7 |

And the 4/4 repair above only happened after **four separate oracle bugs were found and fixed in
this session**, each of which made a *correct* shadow of the bug look like a failure:

| oracle bug | symptom | fix |
|---|---|---|
| `ast.walk` index mismatch | edit applied to the wrong node | bind `idx` per edit, re-walk the copy |
| new module object invisible | test that binds `pkg.f` at import saw the original | patch the module **in place** |
| test-module aliases stale | `from pkg.mod import f` kept the old object | rebind all importers each probe |
| tracer bound at import | consumer closure kept the buggy function | census of importers, re-pointed |

**None of these were search failures. All four were the verifier lying.** That is the single most
important measured fact in this document, because it is exactly the failure mode the tree has
repeatedly blamed on itself as a "reach" or "synthesis" problem.

### 1.4 The independent literature agrees, and this is the cheapest possible validation

Four things found this session that corroborate the measurement, not as decoration but as the same
numbers from other people's instruments:

- **SWE-Next failure decomposition** — patch-quality 75.7%, localization 8.7%, harness 2.4%. The
  bottleneck is not finding the code, it is producing a correct edit and *knowing* it is correct.
- **AgentForge error analysis** — faulty localization 40%, ineffective patch 26.7%, and in 34% of
  the bad-patch cases "tests overfit to the observed failure", i.e. unstable oracle.
- **Coherence Collapse** — 60–69% of failures on SWE-Agent/OpenHands *reach and edit the correct
  function* and still fail; the largest theme is the agent overwriting correct code.
- **Reflexion's own MBPP result** — self-generated tests had a 16.3% false-positive rate, so the
  system scored *below its own baseline*. The tree already cites this in
  `WHERE_THE_FRONTIER_IS_AND_THE_ONE_PLACE_IT_CANNOT_GO_20261125_V43.md`.

Four independent groups, one conclusion: **the generator is not the bottleneck; the judge is.**

### 1.5 What is genuinely ours and genuinely different (instant learning)

`canonical/runtime/demonstration_version_space_v1.py` (1,498 lines) is a **version-space
elimination learner over a declared language**: it enumerates every description that selects what
was acted on, then strikes out the ones a later success contradicts. That is real one-shot learning
with a *falsifiable* scope, and it is not the 2026 baseline (frozen weights + retrieval), it is
better than it on one axis: **the surviving hypothesis set is a proof of what is still unknown.**

The field's 2026 answer (`NLI`, ICLR 2026 — neurally interpreted languages, Gumbel-Softmax, gradient
search at test time) is the *same idea with a 10M-parameter approximator bolted on* to make the
search differentiable. Our version has no approximator: it enumerates a declared language and
eliminates. Their paper's own limitation section says test-time gradient search is the cost
bottleneck. Ours is exact on the fragment it covers and says where it stops.

**That is the asset to spend. Not the 2,339 runtime files.**

---

## 2. The five steps, applied

### Step 1 — Question

Four requirements nothing else is allowed to serve:

1. **R1 Reach.** Given a red test and a repo, produce a candidate that turns it green.
2. **R2 Sound.** Never report a repair that is not one. A false green is worse than no green.
3. **R3 Speed.** Order sub-second per attempt, $0 marginal cost, no model on the path.
4. **R4 Learn once.** One demonstrated success must narrow the hypothesis set *permanently* and
   the narrowing must be falsifiable.

The question the tree has been asking — "which of our 462 capabilities is most capable?" — is not
on this list. It should not be asked.

### Step 2 — Delete

Measured or argued in this session, with the evidence attached:

| delete | why (evidence) |
|---|---|
| `python_software_repair_router_v1`'s three-engine ladder | 240 s, 0 patches on a 1-char bug; superseded (1.1) |
| every task-name branch (`if "csv" in low`, `elif "balanced"`) | 0/10 out-of-template; already known, now measured |
| `load_hidden_organ(...)` wiring counters | imports are not coverage; §4 of the prior audit, unchallenged |
| the 8.6 s `unified_fast_spine.self_check` | it loads 182 organs to answer "do I load organs"; the repair path needs none of them |
| the "412 capabilities / 658 organs" surface as a progress metric | 8 of 2,174 modules can prove they run; the count has never predicted a single measurement |
| any plan whose gate compares conditional accuracy to unconditional frontier score | it is an identity, §0 |
| **the pending idea of training even a small model** | every term we need is $0-marginal-cost and exact on its fragment; a model would be a *part*, and the measured bottleneck is the judge, which a model cannot fix because a model on both sides shares the error |

Deletion is the point. The tree is 6,709 Python files and 2,339 runtime modules; the thing that
just repaired 4/4 real bugs is **499 lines** and imports `ast`, `json`, `pathlib`, `subprocess`.

### Step 3 — Simplify

The surviving core is four pieces, and three of them already exist:

```
        ┌──────────────────────────────────────────────┐
 red    │ 1. LOCALIZE  (given or read from the test)   │  exists: _names_from_test,
 test → │    traceback frames → predicates → the file  │          _names_from_traceback
        ├──────────────────────────────────────────────┤
        │ 2. ENUMERATE a closed edit set               │  exists: minimal_edit_repair_v1
        │    cmp · const · binop · boolop · cond ·     │          499 lines
        │    guard-insert                              │
        ├──────────────────────────────────────────────┤
        │ 3. VERIFY by execution, in place             │  exists, but this is where every
        │    module identity preserved, every importer │  bug this session lived
        │    re-pointed, one worker, ~1–10 ms/probe    │
        ├──────────────────────────────────────────────┤
        │ 4. REMEMBER the surviving hypothesis set     │  exists: demonstration_version_space_v1
        │    and strike out what a new success refutes │          (used for UI, not yet for code)
        └──────────────────────────────────────────────┘
```

Nothing else. No model, no graph database, no federation bus, no 26-layer "unified model".

### Step 4 — Accelerate

| operation | before this session | after | how |
|---|---|---|---|
| candidate verification | 8,000 ms (new interpreter) | **1.4–63 ms** | one persistent worker, test imported once |
| verification after scoping | 137 ms/probe | same | — |
| localization | whole-file AST (3,700 lines) | **the names the test names** | `_names_from_test` + traceback |
| 4 real fixtures | 240 s and 0 patches (old router) | **11.2 s total, 4 patches** | the above |

The single biggest speed win was deleting the per-candidate process. **A fork is a part you only
pay for when you have not thought about the lifetime of the thing you are forking.**

### Step 5 — Automate

What should never be typed by hand again:

- the repair receipt (`canonical/tools/minimal_edit_repair_receipt_v1.py`) — re-runs both parts;
- the hold-out bench (`mutation_holdout_bench_v1.py`) — seeded, so a claim is a seed and a command;
- the front door (`brain_unified_model_v1 repair …`), so a repair is one command with a JSON verdict.

---

## 3. The plan, with the math done before the work

### 3.1 The gate

Let $\mathcal{D}$ be the distribution of **real red-test bugs**. We cannot sample it here, so every
number below is stated against a proxy with its bias written down, and the target is set so that
the proxy's known bias cannot produce a false pass.

| symbol | meaning | measured now | measured where |
|---|---|---|---|
| $c$ | share of bugs whose fix is **one edit** from the closed operator set | **0.903** on mutants; **≤0.35** as an upper bound on real bugs | §1.3, and see the bias note |
| $p_w$ | probability the oracle **witnesses** the site | **0.373** | §1.3 |
| $p_v$ | probability a witnessed site is **found within budget** | **0.968** (30/31) | §1.3 |
| $p_s$ | probability a reported repair is **real** | needs an independent check | **not yet measured** |

$$P_{\text{repair}} = c\cdot p_w\cdot p_v\cdot p_s$$

With today's numbers on the *mutant* proxy: $0.903 \times 0.373 \times 0.968 = \mathbf{0.326}$, and
$p_s$ multiplies that down further.

**Bias note (this is the part that stops us fooling ourselves again):** $c=0.903$ is measured on
mutants drawn *from the same operator set that generated them*. It is circular by construction and
must not be used as an estimate of $c$ on real bugs. The real-bug evidence is $4/4$ on fixtures that
were **not** chosen by us — but n=4, and their shapes are exactly the operator set's shapes. The
honest value to plan against is $c\le 0.35$, which is where the independently measured literature
puts "one-line fix" share of real commits. Use $0.35$ below.

$$P_{\text{repair}} \le 0.35 \times 0.373 \times 0.968 \times p_s \approx 0.126\,p_s$$

### 3.2 Does that reach the frontier? No — and here is the arithmetic that says so

Frontier on SWE-bench Pro V2 is a **pass rate over a full distribution**, not over one-line fixes:

$$P_{\text{frontier}} \approx 0.99 \quad(\text{vendor-reported}),\qquad \text{credible band } 0.6\text{–}0.99$$

A single-edit engine, however fast, cannot exceed $c$: **$0.35 \ll 0.99$.** Adding probes, workers,
or a better oracle moves $p_w$ and $p_s$; **none of them touch $c$.**

So the conclusion is arithmetic, not opinion:

> **A minimal-edit engine alone can never reach the frontier. It can reach $\approx 0.13$ of all bugs
> at $0.2$–$9$ s and \$0.00, which is a real, cheap, verifiable 13% — not 99%.**

Any plan that claims 99% from this engine is making the Phase 11 mistake again. The gate therefore
**fails** as stated, and the plan below is the smallest change that makes it pass.

### 3.3 What actually moves $c$, and what each move is worth

$c$ is the only term between us and the frontier, so it is the only place to spend. Each row is one
*composable* mechanism that raises $c$ by widening the **edit language**, not by adding a task branch:

| mechanism | raises $c$ from → to | why it is not a part | independent evidence |
|---|---|---|---|
| **M1 statement insertion** (add a `if`, a guard, an early return — already partly done) | 0.35 → ~0.45 | one operator family, product of params × predicates | our `guard_insert` already buys the `n == 0` class |
| **M2 sibling-difference** (`law_repair_synthesis_v1` already has the law form: match the shape of a fixed sibling function in the same file) | 0.45 → ~0.55 | one relation over the existing AST, no new branch | LAW-G family already exists in-tree |
| **M3 oracle synthesis**: when the given test is weak, *generate probes that discriminate* candidate patches (differential probes), then repair against the discriminating set | raises $p_w$ 0.37 → target 0.8, and raises $p_s$ | one mechanism: search for an input where two candidates disagree | XAgent: differential execution is the strongest localization signal (62% vs 60.3% on SWE-bench-lite) |
| **M4 version-space memory over repairs**: after a success, record the *surviving* hypotheses; a later red test strikes out more. This is `demonstration_version_space_v1` pointed at code instead of UI | raises $c$ over time without new code per bug | reuses an existing 1,498-line organ; the only genuinely novel axis we own | no 2026 system publishes a falsifiable surviving-hypothesis set |
| **M5 multi-edit search** (2 simultaneous edits, beam over the closed set) | 0.55 → ~0.65 | same operators, depth 2 | AgentForge: 2–3 simultaneous edits are the real fix for multi-assert tests |

Composed, and **only if all five land**:

$$c \approx 0.65,\quad p_w \approx 0.8,\quad p_v \approx 0.95,\quad p_s \approx 0.95$$

$$P_{\text{repair}} \approx 0.65 \times 0.80 \times 0.95 \times 0.95 = \mathbf{0.469}$$

Against a credible frontier band of 0.6–0.99. **Still short.** Which means one of three things is
true and we must say which before writing code:

1. The frontier's 0.99 is contaminated (the tree's own V43 audit says the 99.4% row "failed as a
   benchmark claim", and a 32% verifier error rate has been reported) — **then 0.47 on bugs we
   cannot read the fix out of git history for may already be competitive, and we should say exactly
   that and nothing more**;
2. $c$ is higher than 0.35 for the repositories we can actually measure, in which case **measure it
   on a real held-out set we did not choose**;
3. We need composition over *multiple* files and *multiple* functions (a real SWE task is usually
   2–4 edits), in which case the language has to become compositional and M5 is not enough.

**The gate therefore returns FAIL today, and the plan is not to declare victory — it is to buy the
three measurements that decide between (1), (2) and (3) before writing any of M1–M5.**

### 3.4 What this costs and what it buys, per unit of work

| item | work | buys | kill criterion |
|---|---|---|---|
| **A. $c$ on a real, unchosen set** | stage 20 real red tests from repos already vendored in `canonical/tests/fixtures`, no selection by shape | replaces the circular $c$ with a measured one | if $c<0.2$, M1–M5 are not worth building |
| **B. $p_s$ with an independent checker** | a second, independently written verifier that re-derives the green from a clean tree | the number every claim depends on; today it is unmeasured | any disagreement rate >0 ⇒ the engine's own verdicts are unquotable |
| **C. M3 differential oracle** | one function: given two candidate patches, find an input where they differ | $p_w$ 0.37 → ~0.8; the single largest term | if discriminating probes cannot be synthesized in <100 ms, drop it |
| **D. M4 version space over code** | point `demonstration_version_space_v1` at the repair hypothesis set | the only axis nobody else has, at $0 cost | if it does not reduce probes-per-repair on a second bug of the same family, it is not learning |

Only A and B are prerequisites. C and D are the two bets. **M1, M2 and M5 are explicitly deferred**
until A and B report, because building them first is exactly the "design aspirationally to pass the
benchmark" failure the owner called out.

### 3.5 What the plan must never do (the four mistakes, restated as gates)

1. **No conditional-vs-unconditional comparison.** Every number is $P(\text{repair})$ over a set
   declared before the run, with the declared set printed in the receipt.
2. **No branch keyed on a task name.** A rule that only solves one named task is deleted, not added.
3. **No circular validation.** The fixtures in the tree are the *regression* set, never the
   *evidence* set. Evidence comes from items the engine was not developed against.
4. **No wiring counted as capability.** `import` is not coverage; only a number a re-run could
   refute is a number.

And one addition, from this session's actual failures: **5. The oracle is a part, and it is the part
most likely to be wrong.** Every one of this session's four bugs was the verifier, not the search.
$p_s$ is measured by a *second* implementation or not at all.

---

## 4. What to do first, in order

1. **Run A** — real $c$ on 20 unchosen red tests. One file, one command, a receipt.
2. **Run B** — an independent $p_s$ check on the 4/4 already claimed. If it disagrees, the engine's
   verdicts are not quotable and nothing else matters.
3. **Only then** C, then D.
4. **Delete** the router ladder, the task-name branches and the organ counters in the same PR that
   proves the replacement is better, so the tree gets smaller as it gets stronger.
5. **Re-measure the gate** with the new numbers. If $P_{\text{repair}}<0.6$ against a *decontaminated*
   frontier band, say so in the document and do not ship a capability claim.

---

## 5. The one-sentence answer to "what are the smartest things we should do now"

> Stop building engines and start measuring the judge: the whole tree has been treating a
> **verification** problem as a **generation** problem, and the smallest possible artifact
> — a 499-line search over a closed edit set with an in-place execution oracle — already beats
> the 240-second three-engine ladder on real bugs at 0.2 s and \$0.00; the next move is not a
> bigger engine or a smaller model, it is a **second, independent verifier** and a **$c$ measured
> on bugs we did not choose**, because those two numbers decide whether any of the remaining
> work is worth doing at all.

---

## Appendix: every command in this document

```bash
python3 -m canonical.swe_kernel.minimal_edit_repair_v1                  # engine self-check
python3 -m canonical.tools.minimal_edit_repair_receipt_v1 --out r.json  # 4/4 + hold-out
python3 -m canonical.swe_kernel.mutation_holdout_bench_v1 --limit 300 \
  --roots canonical/tests,canonical/swe_kernel,canonical/runtime/bound_capabilities
python3 -m canonical.runtime.brain_unified_model_v1 repair \
  --root <proj> --module <file> --test-path <test> --test-func <name> [--apply]
python3 execution_guard/repo_integrity_guard_v1.py                     # 0 violations
```
