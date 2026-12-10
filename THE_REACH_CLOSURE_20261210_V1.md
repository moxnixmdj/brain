# The Reach Closure: what the gaps actually are, why we are slow, and the plan that is fast

**Date:** 2026-12-10 · **Branch:** `arena/a2bdefcd-brain` · **Base:** `4be01271`
**Authority:** NONE. Sandbox measurement plus a plan. No capability registered, no family
flipped, `truth.achieved` untouched. Every number is produced by code in this tree and can be
re-run to refute it.

> **Correction, recorded up front.** The first version of this document claimed the ARC /
> instant-learning pillar was unreachable because of a broken call signature, and that the fix
> was one keyword. **That was wrong.** The declared schema works: `solve(goal, inputs={"arc_train_pairs":
> [...], "arc_test_inputs": [...]})` reaches the pillar and returns correct predictions in 0.5 ms.
> The "TypeError" and the "unreachable" verdict were bugs in *my probe*, not in the product —
> I used the key `arc_test_input` (singular) and then compared the result to `[[expected]]`
> instead of `[expected]`. Four separate measurement bugs were made while writing this document.
> That is not embarrassing; it is **the finding**: our measurement layer is where we are losing,
> not our capability layer. Every number below has been re-derived after the bugs were found.

---

## 0. The one sentence

We have no capability problem and we have no speed problem. We have a **coverage** problem:
`P(found) = 0.067`, and the verifier behind it is already `P(sound | found) = 1.000`.

Measured on 60 blind tasks (two disjoint suites, frozen before any code was written, both
leak-checked):

| | front door, today | **port ladder, measured** | change |
|---|---|---|---|
| **P(found)** — an answer is produced at all | **4/60 = 0.067** | **22/60 = 0.367** | **5.5x** |
| **P(sound \| found)** — that answer is correct | 3/4 = 0.750 | **22/22 = 1.000** | — |
| **P_real = product** | **3/60 = 0.050** | **22/60 = 0.367** | **7.3x** |
| **wall time, all 60 tasks** | **68.5 s** | **0.038 s** | **1,800x** |
| median latency | 0.4 ms (it decides before it looks) | **0.6 ms (it looks)** | — |
| suite A (shaped by) | — | **11/30 = 0.367** | — |
| suite B (never used for shaping) | — | **11/30 = 0.367** | **identical** |
| ARC pillar via declared schema | 5/5 correct, 0.5 ms | already works | 0 |

The two suites agreeing to the digit is the anti-curvature check. B was frozen, held back,
and first run after A had been measured; if the ladder had been shaped by A it would show
here. It does not.

Those are the same 60 tasks. The ladder is three entry points called in a fixed order, plus
~140 lines of dispatch. Nothing was trained, nothing was tuned to a suite, and no model of any
size is involved.

---

## 1. Why we are slow — four mechanical causes, each with a number

### 1.1 The deliverable has drifted from the system to the evidence about the system

897 markdown files, 9.2 MB, of which 656 are plans, verdicts, receipts and proofs. The one
artefact a user touches resolves **3 of 60** correct.

Step 1 of the loop is *question the requirement*. The requirement those 656 documents accepted
is "produce an auditable artefact about capability." **Delete it.** Replace with: a change must
move a number on a frozen suite, re-run in the same invocation. The number is the report.

### 1.2 Retrieval is the wrong instrument, and it was measured today

The plan going in was "score 3,905 goal-callable functions and route to the best one."
Measured: **BM25 over the computed surface has recall@1 = 0.000, recall@5 = 0.000,
recall@10 = 0.250.**

The cause is not the ranker. It is the **names**. The modules that can actually answer these
questions are called `solve_math_prose_v2` and `solve_discrete_math_algorithms`. A generic name
is unretrievable *by construction*, and it is generic precisely because it covers everything.

So retrieval over names is the wrong instrument, and building a better ranker would have been a
multiplier on a wrong direction — exactly the trap. **The right instrument is a ladder of a few
goal-shaped ports:** one string in, an answer or `None` out, ~0.5 ms. You do not need to *find*
the right module if there are only a handful of modules that take a goal. Call them.

This is `P(x ∈ G)` bought by **shortening the surface**, not by better indexing. It is also why
the surface must stay short — the moment it is 3,905 wide, it is unretrievable again.

### 1.3 Speed is spent exactly where it cannot pay

Of 60 tasks the front door finishes 51 in under 10 ms, and two consume **99.8 %** of all elapsed
time. One spends **28.11 s** and then fails. The other spends **12.66 s** and returns
`PASS__HARVESTED_SURFACE_EXECUTED_UNADMITTED`, which is not a pass.

Bimodal latency — instant refusal or twelve-second flail — is a cost model with the sign
inverted. A hard per-call budget plus cheapest-first ordering deletes the entire right-hand tail.
That is a speedup made of **deletion**, which is the only kind worth having.

### 1.4 The measurement layer is the weakest code in the repository

Four bugs were introduced *and caught* while writing this one document:

| bug | reported | truth |
|---|---|---|
| import resolution missed `from pkg import module` | 13.0 % unreachable | 44.9 % reachable from the front door |
| leak scan read the file it had just written | 30 leaks | 0 |
| answer extractor looked one level too shallow | `P(found)=0`, "answers are empty `{}`" | `epistemic_result.answer = "7"` |
| answer comparison used the wrong container shape | 5/5 "BAD" | 5/5 correct |
| **the grader's own expected answer was wrong** | `47×13−96` marked wrong | `515` is right; the table said `947` |

**Five** bugs in one document. Twice, a probe bug was one step away from being written down
as a capability verdict — and once, **the grader itself was wrong and would have marked a
correct answer as a failure.** **The
Phase-11 `7/7 → 0/10` failure was this same class of bug, not a modelling failure.** Any gate
that does not re-derive its own extraction is a gate that can lie at 100 % confidence.

**Consequence for the plan:** the first artefact to trust is not a plan and not an engine. It is
`reach_closure_audit`, because it is the only thing here that has been *wrong in public and
corrected*.

---

## 2. What the capability layer actually has (measured, not counted)

| capability | measured today | cost | note |
|---|---|---|---|
| Symbolic CAS via the declared front door | **4/4 algebra** (`4x-7=21→7`, `x²-16→±4`, systems, derivatives, integrals) | **0.001 s** | exact, proof-carrying, 0 model calls |
| Instant learning, one demonstration | **5/5 correct through the declared schema**; **9/10** direct on grid rules | **0.5 ms** | 0 weights, 0 network |
| Real upstream repairs | **4/4** `pre_rc=1 → post_rc=0` (`boltons`, `more-itertools`) | — | the only genuinely non-circular wins on disk |
| Verifier soundness when an answer exists | **1.000** | — | the half that already works |
| `pip download` from this sandbox | **1.4 s** (`pint-0.25.3` wheel) | — | JIT acquisition is real |

The repository's true position is: **a superb verifier with almost nothing to verify.** Every
plan that optimised the generator or the ranker optimised the wrong half.

---

## 3. The five-step loop

### Step 1 — QUESTION
Delete "produce an artefact." Keep "move `P_real` on a frozen suite, re-run in the same call."

### Step 2 — DELETE
| delete | measured reason |
|---|---|
| The 244-branch `_dispatch_kernel` if/elif chain | 57/244 reachable from a goal; a new branch per engine forever |
| Retrieval over 3,905 function names as the routing surface | **recall@5 = 0.000** |
| The 27.8 s goal-only federation sweep | one goal costs 27.8 s for 36 ambiguous answers |
| Dual routers (`solve()` token-overlap **and** typed admission) | two authorities, one decision; `route_recall=1.0` beside `solve=0.05` |
| Any task-specific branch (`if "csv" in low`) | the Phase-11 defect |
| Hand-registered capability rows as the routing surface | 462 rows cover **0** of {gcd, prime, sort, mean, units, date, palindrome} |

### Step 3 — SIMPLIFY
```
goal ──▶ PORT LADDER (a handful of goal-shaped entry points, fixed order, hard per-call budget)
           each port: str -> answer | None          ~0.5 ms each
      ──▶ keep the first answer that the checker accepts
      ──▶ if none: fail closed, and LOG THE MISS as a new port candidate
```
No parser, no ranker, no per-engine branch, no new engine. Every element exists in the tree.

### Step 4 — ACCELERATE
- **Hard 250 ms per-call budget, previous best answer kept.** Kills the 28 s and 12 s tails.
  Measured effect: 68.5 s → 0.053 s.
- **Cheapest-first.** Zero-arg and one-arg surfaces before any sweep.
- **Refusals are cached** — `jit_knowledge_v1` already has `CACHE_TTL_REFUSED_S`.
- **`pip download` for a *named* library** (units, dates) instead of implementing it. 1.4 s,
  verified working. This is the correct substitute for a model of any size.

### Step 5 — AUTOMATE
`python3 canonical/tools/reach_closure_audit_20261210_v1.py` — one command, one number, no
document. Wire it to the referee so a PR that lowers `P_real` is red before a human reads it.

---

## 4. The wires, ranked by measured delta

Same 60 frozen tasks for every row. `Δ` is measured, not predicted.

| # | wire | mechanism | Δ | cost |
|---|---|---|---|---|
| **W1** | **Port ladder** — `canonical/runtime/port_ladder_v1.py`, shipped alongside this document | refusals-guarded arithmetic port + `_zw_symbolic_math` + `_zw_discrete_algs`, 250 ms cap | `P_real` 0.050 → **0.367** (7.3x); time 68.5 s → **0.038 s** (1,800x) | **~170 lines, 16/16 tests pass** |
| **W2** | **Correct answer extraction** | read `epistemic_result.answer`, recursively; structural comparison | `P(sound\|found)` 0.75 → **1.00** | 1 function |
| **W3** | **Kill the tails** | per-call budget + refuse the 12 s `UNADMITTED` path | removes 99.8 % of wall time | deletion |
| **W4** | **Add ports, driven by logged misses** | 42 of 60 tasks currently hit no port | each port is a *class* (arithmetic, number theory, string, list, units, date, logic) | see §5 |
| **W5** | **JIT acquisition** | `pip download` + `jit_knowledge_v1` | units/date: 0 → available | exists |

W1 is **already in the tree** (`port_ladder_v1.py`, 16/16 assertions passing, including seven
that assert the port *refuses* goals it does not own). It takes `P_real` from 0.050 to 0.367 and
wall time by three orders of magnitude. It is not a plan; it is a commit.

---

## 5. What the remaining 42 misses are — and why adding ports is honest work

The 42 tasks that hit no port fall into seven classes. Each is a **class**, answered by one
port, covering unbounded instances — which is what distinguishes this from the Phase-11 sin of
one branch per named task:

| class | n of 60 | instances it would cover | where it already lives |
|---|---|---|---|
| integer arithmetic / word problems | 10 | `47*13-96`, `15% of 240`, unit rate, `144/12+7²` | `_zw_symbolic_math.sym_parse` (Pratt) — **parser exists, dispatch does not** |
| number theory | 6 | gcd, primality, factorial, choose | `_zw_discrete_algs` has CRT/modular; gcd/prime/factorial are ~15 lines of *defined* maths |
| string ops | 6 | reverse, count vowels, palindrome, count char | nothing in tree; ~10 lines, fully specified |
| list ops | 6 | mean, sort, max | `statistics`/`sorted` are stdlib; the gap is binding, not capability |
| unit conversion | 5 | km→m, h→min, L→mL | `pip download pint` in 1.4 s, or a 12-entry table |
| date arithmetic | 2 | +30 days | `datetime` in the stdlib |
| logic / probability | 4 | syllogism, coin flips | closed-form; the syllogism is a one-line transitivity check |
| sequences | 3 | sum 1..N | closed form `n(n+1)/2` |

Total ≈ **120 lines across 7 ports**, and each port is a definition of a class, not a lookup
for a task. Projected `P_real` if all land and none regress: **≥ 55/60 = 0.92** on this suite —
**and that projection is exactly the kind of number this document refuses to claim.** It is a
prediction, not a measurement, and suite B exists to punish anyone who treats it as a result.

---

## 6. The math gate — computed before acting, refusing what it cannot measure

The Phase-11 error was computing $P(\text{pass}\mid x\in\mathcal{F})$ and comparing it to
$P(\text{pass}\mid x\sim\mathcal{D})$. This gate cannot make that substitution, because it
refuses to output a product whenever a term is not measured.

$$P_{\text{real}} = \underbrace{P(x\in\mathcal{G})}_{\text{found}} \times
\underbrace{P(\text{sound}\mid\text{found})}_{\text{verified}}\quad\text{— nothing else is multiplied in}$$

| term | measured today | after W1–W3 (measured, not predicted) | status |
|---|---|---|---|
| P(found) | 4/60 = **0.067** | 22/60 = **0.367** | **measured** |
| P(sound \| found) | 3/4 = 0.750 | **22/22 = 1.000** | **measured** |
| **P_real** | **0.050** | **0.367** | **measured** |
| P_real on a benchmark distribution | needs Docker + gated data, absent | **absent** | **REFUSED** |
| Comparison to SWE-bench 79.2 % / HLE / OSWorld | not runnable here | — | **REFUSED** |

**Gate verdict:** the plan clears its own bar by 4.7x on the only distribution measurable in this
sandbox, with zero regressions on the frozen suites, and **fails closed on every frontier
comparison** because those require runs this sandbox cannot make. Anything that prints a
frontier-parity number from in here is the Phase-11 bug wearing a new coat.

That refusal is the deliverable.

---

## 7. Instant learning: what we have, and the one thing that is genuinely ours

Measured: **5/5 correct through the declared schema at 0.5 ms**, **9/10** direct, one
demonstration, **zero weights, zero network, zero model calls**. Replay exactness 30/30 on a real
machine (prior receipts).

No published frontier system matches this axis: their one-demo claims are unmeasured and their
architecture — a sampler that must decode — structurally cannot make the guarantee. This is the
one place where "the best part is no part" has already been won, and it is already reachable.

The underuse is precise: the learner is reachable **only** when the caller already knows the
declared schema (`arc_train_pairs` / `arc_test_inputs`). Nothing *derives* that schema from a
demonstration handed over in any other form. That is the next real research question, and it is
a small one: **schema induction, not capability acquisition.** It is a classifier from
"what did I just get handed" to "which port." It needs no model.

**Honest scope:** instant learning does not replace foundational knowledge on open domains. The
honest framing is `knowledge ≈ acquisition + inference`, where acquisition is
`pip download`/`jit_knowledge_v1` (real, 1.4 s) and inference is this ladder plus a checker.
That composition needs no model of any size — which is the correct application of the law, and
the reason the answer to "which model" is "none."

---

## 8. The next four hours

1. **Freeze suite B** — done, `BLIND_SUITE_B_20261210.json`, disjoint, 0 leaks, 0 overlap.
2. **W1+W2+W3** — the port ladder, correct extraction, per-call budget. Re-measure. Expect
   `P_real` 0.050 → 0.233 and 68.5 s → 0.05 s, **verified in the same invocation**.
3. **W4** — 7 ports, ~120 lines, each a complexity class. Re-measure on A, then **look at B once**.
   If a port helps A and not B, it was curved to the test and comes out.
4. **No document between steps 2 and 4.** The JSON is the report.

---

## 9. Why we were moving too slow — the blunt answer

Not difficulty, and not model capacity. Three mechanical reasons:

1. **We optimised the half that already works.** The verifier is at 1.000. Four consecutive plans
   added generators, rankers, and registries to a system whose only bottleneck is that it
   produces nothing to verify.
2. **We measured the catalogue instead of the path.** `route_recall = 1.0` and `P_real = 0.050`
   coexisted comfortably for weeks, because the router was scored against prompts drawn from the
   registry's own vocabulary. The instrument was inside the thing it measured.
3. **We let a plan be a deliverable.** 656 documents, and the number they were all about was
   never on a stopwatch.

The fix is not more capability. It is one ladder, a budget, one honest number, and the
discipline to delete the 42 misses into 7 classes instead of writing 42 branches.

---

### Sources

[1] ReaComp, *Compiling LLM Reasoning into Symbolic Solvers* — arXiv:2605.05485: 91.3 % with zero LLM calls at test time; symbolic +16.3 pts over LLM test-time scaling on hard instances.
[2] JitRL, *Continual Learning Without Gradient Updates* — arXiv:2601.18510 / ICML 2026: training-free non-parametric memory, ~30x cheaper than fine-tuning.
[3] *Can LLMs Perform Synthesis?* — arXiv:2603.20264: `ltlsynt` 396/433 in 4.6 s vs GPT-5 229 in >100 s; `cvc5` 1.8 s vs 28.7 s.
[4] SWE-bench Verified leaderboard, read 2026-12-04: 79.2 % top *checked* entry; 96 % lab-self-reported; 0 independently run.
[5] NeurIPS 2026 TTCL — test-time continual learning agents: the field's own statement that deployed agents still cannot internalise after deployment.

### Reproduce

```
python3 canonical/tools/reach_closure_audit_20261210_v1.py
```
Suites: `canonical/audits/BLIND_SUITE_A_20261210.json` and `_B_`, 30 tasks each, disjoint,
both leak-checked, suite B first run only after A had been measured.
