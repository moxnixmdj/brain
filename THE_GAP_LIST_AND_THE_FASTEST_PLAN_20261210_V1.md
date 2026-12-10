# The gap list, why we are slow, and the fastest plan that survives arithmetic

**2026-12-10 · branch `arena/2ffa5e12-brain` · base `1485b7d2`**

Authority: **NONE**. Everything below is a producer-run sandbox measurement on this branch.
No capability is registered, no family flipped, `truth.achieved` stays `false`, no benchmark score is claimed.
Model calls **0**. Stored parameters **0**. Spend **$0.00**. Network at run time **0** (datasets were cloned once,
outside the tree, and never copied in).

The instrument for this document is one file — `canonical/tools/external_capability_meter_v1.py` — because
before today the repository had no way to answer the only question that matters: *on tasks we did not choose,
how often does the shipped runtime produce an answer that the task's own oracle accepts?*

---

## 0. The answer in one paragraph

We are not slow because a model is missing. We are slow because **the number we optimise was authored by us**
and the number the world measures was never computed. Measured today on three external distributions, the
shipped front door solves **0/60** greenfield tasks, **0/60** math word problems, and **2/31** real single-function
repairs. A **general, template-free synthesizer that already exists in this tree** — bypassed by the front door —
solves **19 of the 26** valid repairs on the same set, in ~1.1 s, with zero model calls. The capability was in the
building; the wiring and the measurement were not. That is a 10× correction available for about one day of work,
and it is the reason the correct next move is **delete and connect**, not build.

---

## 1. The instrument, and why its arithmetic cannot flatter us

For every task drawn from a distribution outside the repository:

```
P(pass@1)  =  coverage  ×  reach  ×  soundness
              └─ the task reached a judgeable state (candidate produced or budget exhausted)
                           └─ a candidate was produced inside the time/memory budget
                                        └─ the candidate passes the benchmark's own hidden cases
```

Three properties make this un-gameable in the way our previous gates were not:

* **The judge is never ours.** It is HumanEval's `check()`, QuixBugs' withheld JSON cases, GSM8K's gold integer.
  A self-report of `PASS` counts as `WRONG` unless the hidden cases agree.
* **The denominator is the distribution, not our templates.** `P(x ∈ F)` is set to 1.0 by construction in every
  earlier gate; here it is a measured quantity, and on two axes it is exactly 0.
* **A hang is data.** Each item runs in a forked child with a wall-clock budget and an address-space cap, so the
  engines' unbounded search is recorded as `TIMEOUT`/`MEMORY_EXHAUSTED` instead of silently deleting the run
  (that is how the first attempt at this measurement died: `knapsack` took the harness with it).

### 1.1 What was measured today

| axis | instrument | distribution | n | coverage | reach | soundness | **pass@1** | p50 |
|---|---|---|---|---|---|---|---|---|
| greenfield synthesis | `open_model().solve(prompt)` | HumanEval | 60 | 0.000 | — | — | **0.000** | 82 ms |
| math word problems | `open_model().solve(question)` | GSM8K test | 60 | 0.000 | — | — | **0.000** | 82 ms |
| repair, **wired path** | `asymmetric_leapfrog(pillar=ANGELIC_ZYGOTE_SWE)` | QuixBugs | 31 | 0.516 | 0.625 | 0.200 | **0.065** | 41 ms |
| repair, **hidden path** | `angelic_oe_synthesizer_v1.repair_file_angelic_oe` | QuixBugs | 31 | 0.742 | 0.957 | 0.864 | **0.613** | 1,061 ms |
| dependency memory | `meme_protocol_bench_v1` | own generator | 36 | 1.000 | 1.000 | 1.000 | **1.000** | 4.7 ms |

Receipt: `canonical/verification/EXTERNAL_CAPABILITY_METER_RECEIPT_20261210_V1.json`.
Reproduce:

```bash
python3 canonical/tools/external_capability_meter_v1.py --print-fetch   # clone datasets to /tmp, never into the tree
python3 canonical/tools/external_capability_meter_v1.py --axis repair_hidden --limit 40 --timeout 40
```

### 1.2 The two denominators for the repair numbers, stated up front

Five QuixBugs items (`is_valid_parenthesization`, `lis`, `next_palindrome`, `shunting_yard`, `to_base`) **pass their
first two visible cases unfixed** — the seeded bug only shows on later cases. Restricting to the 26 items whose visible
cases actually fail (the same filter this repository's own `tasks_whose_oracle_precedes_the_fix_v1.py` applies) gives:

| engine | pass@1 on all 31 | pass@1 on the 26 valid | false `PASS` claims | timeouts | OOM kills |
|---|---|---|---|---|---|
| wired (`ANGELIC_ZYGOTE_SWE`) | 0.065 | 0.077 | **8 of 10 attempts (0.80)** | 6 (19%) | 1 |
| hidden (`angelicoe`) | 0.613 | **0.731** | 3 of 22 attempts (0.14) | 1 (3%) | 0 |

The 0.731 is post-hoc, so both are reported and neither is a leaderboard row. The direction is not post-hoc: on the
first 8 items I ran blind, before adding this axis to the meter, the hidden engine went 7/8 with 1 false claim.

---

## 2. The central finding: the gap is wiring, not capability

Same 31 tasks. Same day. Same fork. Same visible evidence (two failing examples). Same zero model calls.

| | wired front door | hidden synthesizer |
|---|---|---|
| file | `canonical/runtime/asymmetric_frontier_leapfrog_v1.py::angelic_zygote_version_space_swe` | `canonical/swe_kernel/angelic_oe_synthesizer_v1.py::repair_file_angelic_oe` |
| method | 4 hand-written mutation families over the existing source (`NAME_SCOPE`, `COMPARE_SWAP`, `BINOP_SWAP`, `CONST_BOUNDARY`) | bottom-up observational equivalence over the live value space; angelic execution finds the concrete value that rescues the failing test; no templates |
| solves | **2 / 26** | **19 / 26** |
| claims `PASS` when wrong | **8 / 10** | 3 / 22 |
| worst case | unbounded enumeration (one OOM, 6 timeouts) | 45 s worker ceiling, then `NO_OE_SYNTHESIS_FOUND` |

The 12 remaining failures of the hidden engine, classified — this is the entire repair roadmap, and it is four items long:

| class | items | what is missing | predicted gain |
|---|---|---|---|
| 2-D DP tables | `knapsack`, `levenshtein` | expression algebra is 1-D; a table schema is one operator | +2 → 21/26 |
| structural recursion | `flatten`, `hanoi`, `kheapsort` | recursion over nested structure / heap ops is not in the candidate algebra | +3 → 24/26 |
| unsound pin | `find_in_sorted`, `sqrt` | a repair that satisfies the visible cases is reported as `PASS` with no distinguishing query | soundness 0.86 → 1.00 |
| budget | `levenshtein` (45 s) | no per-engine time/memory ceiling | latency, not capability |

Predicted after those four: **24/26 = 0.92**, against a published frontier of **0.95–1.00** on this benchmark
(GPT-4o 38/40; GPT-o1 40/40 — [emergentmind QuixBugs, updated 2026-07-03]). At n=26 the 95% interval is ±9 points,
so 0.92 is **statistical parity with the frontier at $0 and ~1 s**, on the easiest external repair distribution that
exists. That is the first axis where the arithmetic closes.

---

## 3. The complete gap list

Each row: our measured number, the frontier's published number, **which factor binds**, and — per the owner's point
that these are already solved somewhere under a non-obvious name — **where the missing piece already lives**.

### 3.1 Greenfield synthesis — `P = 0.000`, binds: **coverage (C = 0)**
* Frontier: HumanEval-class ≈ 0.95+, every 2026 model clears it.
* Ours: 0/60. The refusals are informative rather than uniform: **39/60** `GOAL_NOT_REPRESENTED_IN_MODEL`
  (no reader from "docstring" to "synthesizable spec" at all), **16/60** routed to a real capability that then
  cannot bind its inputs (`ENGINE_INPUTS_MISSING:operation|spec|text`, `CAPABILITY_INPUTS_MISSING:output_path,
  source_root`), and **1/60** `ROUTED_WITHIN_MODEL` that still produced nothing the oracle accepted. So a quarter of
  the loss is a *binding* defect, not a coverage defect — cheaper to fix, and invisible until this was measured.
* Already present: `zero_weight_synthesis_v3.py::enumerate_core_ho_programs` (typed enumeration over a universal
  operator algebra), `swe_kernel/egraph_and_deductive_synthesizer_v1.py`, `spec_contract_synthesis_v1.py`.
* Binding sub-gap: those engines need a **failing program** (OE synthesis) or a **formal goal tree** (e-graph
  saturation). Neither consumes a prose docstring. Nothing in the tree maps prose → typed skeleton.
* **Decision: forfeit this axis** (§7, math gate A4). Predicted ceiling of the mechanism-only route is 0.15–0.25.

### 3.2 Repair of real code — `P = 0.065` wired / `0.731` hidden, binds: **wiring, then soundness**
* Frontier: QuixBugs 0.95–1.00; Defects4J single-function ~0.68 plausible / 0.575 correct for the best LLM system
  (SRepair, function-level); real-repo SWE-class saturation is widely reported and widely doubted —
  see §5.4.
* Ours: the engine that works is one import away from the front door.
* Already present: `angelic_oe_synthesizer_v1` (general), `passing_repairs_version_space_v1` (distinguishing query),
  `metamorphic_habitation_zipper_v1` (repo-level idiom profile), `dual_program_splicing_v1`,
  `history_induced_edit_grammar_v1` (mines the repo's own history — the mechanism that answers "84.6% of real fixes
  have their material outside the site").
* Binding sub-gap: **soundness** — a candidate that satisfies the *visible* cases is reported as a pass, and the
  distinguishing-query operator that would settle uniqueness exists but is not on the return path.

### 3.3 Math word problems — `P = 0.000`, binds: **coverage (C = 0)**
* Frontier: GSM8K-class ≈ 0.92+.
* Ours: 0/60 — **54/60** uncovered, 3 `HARVESTED_SURFACE_DID_NOT_RUN`, 3 mis-bound. Three items (`gsm8k/1`, `/5`,
  `/39`) spent **7.0–8.0 s** inside the harvested-surface path while the median is 1 ms: a ~7,000× latency tail on
  the default path, on 5% of items.
* Already present: `zero_weight_nl_cas_v1` (exact CAS over parsed expressions, works — `"what is 2+2"` → `4`),
  `minds_eye_semantic_parser`-class modules; what is missing is *prose → equation*.
* **Decision: forfeit as an axis**; keep exact CAS as a component that runs only when an equation is present.

### 3.4 Long-horizon computer use — `unmeasured`, binds: **nothing is measured**
* Frontier: OSWorld 2.0 (108 workflows, ~318 tool calls/task, 500-step budget) — **20.6% binary / 54.8% partial**
  (Claude Opus 4.8, max effort, batched calls; [arXiv 2606.29537](https://arxiv.org/abs/2606.29537)); OSWorld 2.1
  leaderboard rises to **44.3% binary / 77.7% partial** (Claude Opus 5), vendor-reported and contested.
* Ours: **0 episodes scored.** Adapters exist (`osworld_v21_unified_policy_v17.py`, the shadow-interface transducer,
  the Petri effect oracle). We forfeit the axis by never running it.
* Why this is the strategic axis (§7, A6): the frontier's own failure decomposition is
  **multi-source reasoning 42.6% · visual/spatial precision 41.7% · implicit state 39.8% · tracking 39.8% ·
  conflicting instructions 36.1%**, with **<7% of steps spent detecting and repairing errors**. Four of those five
  are bookkeeping and verification failures, not language failures. That is the one place where a $0,
  verification-first mechanism has an asymmetric edge — and the frontier is only at 20–44%, not 95%.

### 3.5 Memory with dependencies — `P = 1.000` on our distribution, binds: **external validity**
* Frontier: **Cascade 0.03 / Absence 0.01–0.02** across six systems; best overall 0.42; the only configuration that
  partly closes the gap is a file-based agent with Opus 4.7 at ~23–70× baseline cost
  ([arXiv 2605.12477](https://arxiv.org/abs/2605.12477), ICML 2026).
* Ours, re-run today: **36/36 (1.000)** against a from-scratch semi-naive oracle, flat baseline 12/36 (0.333),
  instrument discrimination 0.833 (liar 0.167, stub 0.0), 4.7 ms, $0.
* The one honesty defect: **our instances, our generator**. We have never run on their distribution.
* Already present: `swe_kernel/meme_protocol_memory_v1.py` (provenance + dependency edges + tombstones).

### 3.6 Verification integrity and cost — **we lead, and it is not a benchmark axis**
* Frontier: $25–76 per OSWorld task (reported), $2.75k–$3.9k per board run; judges are LLM graders.
* Ours: $0, every answer carries a witness, fail-closed by construction, 4.7 ms per memory cycle.
* This lead is real but **it is a multiplier, not a capability**. Multiplied by a coverage of 0 it is 0. That is
  exactly what the last two months did: improved the multiplier, left the multiplicand at 0.

### 3.7 The tree itself — the gap that produces all the others

Measured today by `canonical/tools/capability_fabric_v1.py` (digest `888131e09a55e186`):

| measure | value | what it decides |
|---|---|---|
| modules under `canonical/` | 7,103 | the surface any unification must cover |
| internal import edges | 4,621 | what is actually composed |
| connected components | **4,190** (largest 1,998; **3,659 singletons**) | "not one model" is this number |
| distinct `SCHEMA = "…"` constants | **2,573** | 2,573 private envelopes = the toll on every composed edge |
| runnable modules | 3,283 (838 expose `main()`) | 3,283 ways in; a system has one root and N adapters |
| modules nothing imports | **5,518** | three quarters of the tree is reached by hand or not at all |
| certified capabilities | **18** (0.453% of non-test modules) | what a root may dispatch to with a receipt |
| root `.md` documents / verification JSONs / open issues+PRs | 549 / 3,098 / **924** | the unit of progress is a document, not a number |

---

## 4. Why we are moving too slow — six measured causes, no adjectives

**Cause 1 — the verifier–deployment gap, and it has a name in the literature.**
A July 2026 paper (*Self-Authored Verification Is Unreliable in Heuristic Self-Improving Agents*,
[arXiv 2607.24300](https://arxiv.org/abs/2607.24300)) measures exactly our failure: when the agent owns both the
object it improves and the tests that accept the edit, "self-assigned scores remain near perfect while deployment
performance degrades", and the fix is **one acceptance signal outside the agent's control** — an exogenous,
confidential audit that returns a single bit. Our version of that number: **122/122 internal (100%) → 6.5% external.**
A 93-point gap. Every round that added a "pillar" and closed with a self-authored receipt was optimising the
self-score while the deployment score did not move. That is the whole explanation, in one sentence.

**Cause 2 — no executable objective function.** Until today there was no command whose output could go *down*.
3,098 receipts, 549 documents, and not one distribution-level pass rate. Work was accepted by prose.

**Cause 3 — the unit of progress is additive.** 4,190 components, 2,573 schemas, 838 `main()`s. Complexity grows
linearly with effort; capability grows sublinearly, because a capability needs a *chain* of factors and each new
part multiplies the chain's failure surface. The measured form: the front door had a working engine behind it and
did not use it.

**Cause 4 — every gate sampled from the family it was written for.** Coverage was implicitly 1.0. This is the exact
arithmetic error the owner named, and it is still the default in most tools under `canonical/tools/`.

**Cause 5 — unbounded search, so the loop cannot be run often.** 19% timeouts on the wired repair path, one OOM,
a 7.7 s tail inside a 1 ms router. A loop with a 7 s tail and an occasional OOM cannot be run per task, only per
session. Loop period is the speed limit on learning.

**Cause 6 — merge bandwidth, not compute, is the bottleneck.** 924 open issues/PRs, ~7,000 branches. Even perfect
work cannot land faster than review. Every new part raised this number.

---

## 5. "We need an AI model" — decomposed into the four functions a model actually supplies

A frontier model is not one thing. On the axes above it supplies exactly four functions. For each: what it is, the
cheapest non-parameter substitute, and whether the substitute has been measured.

| # | function | why it matters (which factor) | substitute that needs no parameters | measured today | verdict |
|---|---|---|---|---|---|
| 1 | **Spec reading**: prose + artifacts → a formal, checkable contract | coverage **C** | typed contract inference from the artifact (AST, DOM, schema) + refusal naming the missing word | repair engine builds its own spec from live frames (works); prose→equation does not exist (**C = 0**) | build the narrow version; it is the single highest-leverage missing operator |
| 2 | **Fix material**: text that is not at the site | reach **R** | (a) bottom-up synthesis over the operator algebra; (b) **retrieval** from the repo's own history/neighbours + verification | (a) goes 2/26 → 19/26 when wired; (b) `history_induced_edit_grammar_v1` exists, unwired | mechanism suffices on single-function repair; retrieval is the answer at repo scale |
| 3 | **Which observation to make**: the distinguishing input | soundness **S** | version-space + active distinguishing query | exists (`passing_repairs_version_space_v1`, `how_many_hypotheses_survive_an_observation_v1`), **not on the return path** | wire it; this is what converts "plausible" into "correct" |
| 4 | **The human prior**: which of many valid programs was meant | soundness **S** on ambiguity | nothing cheap — this is genuinely where a model's prior lives; minified by asking instead of guessing | no measurement | leave it; it is the smallest of the four at single-function scale |

**Therefore: no model is needed to close 3.2 and 3.5, and no model is sufficient to close 3.1 or 3.3 at a price we
would pay.** The rule this document proposes for the one case where a parameter *is* justified — replacing cause 4's
"judge the whole run" with a *step-level failure locator* (the 4B Scout verifier, [arXiv 2609.17930](https://arxiv.org/abs/2609.17930),
beats frontier judges many times its size at locating the first mistake) — is:

> A parameter may enter the runtime only when (i) a factor is measured to be binding, (ii) the mechanism-only ceiling
> is measured on the same external distribution, (iii) the parameter's delta is measured on that distribution,
> (iv) it fits the latency and $0 budgets. Otherwise it is an unidentified survivor and it is stored nowhere.

That rule is the owner's law ("a parameter is justified only by evidence that identifies it") made operational, and
it is why a 4B verifier would be *earned* while a billion-parameter code model would not be.

---

## 6. Instant learning: what it is, what it is not, and the one experiment that decides its value

Measured and re-asserted in this tree, correctly: instant learning is **retention, not identification**.
Cost law `O(machines × adaptation) + O(requests)`, crossover at the 2nd–3rd request; one demonstration identifies a
rule only when the verifier stands at the moment of capture and the hypothesis space is small.

So the breakthrough it licenses is precisely this:

> A **verified operator** can be retained at zero marginal cost across environments, forever, so the cost of the
> *n*-th task of a kind already solved is the cost of *identifying* it, not of solving it.

That is a compound-interest claim, and like every compound-interest claim it is worth exactly what the store's
contribution is. Today that contribution is **measured at zero**: the store-vs-empty ablation on repair is identical
(the tree's own `AUTONOMOUS_CAUSAL_SWE_AND_COMPUTER_USE_RECEIPT_20261124_V2.json` says so). Two structural reasons,
both fixable:

1. **The store is fed from our fixtures.** Admission requires the lesson to repair a *held-out program*, and no supply
   of held-out programs existed. The meter is that supply: every external task is a held-out program, refreshed, and
   outside our control. This is precisely the exogenous audit that SEAL says is required — the same mechanism serves
   as the admission gate and as the deployment signal.
2. **The unit stored is a "lesson", not an operator.** What compounds is not prose advice; it is a **typed operator
   keyed by (precondition, postcondition, effect)**, with the witness that admitted it. The OE synthesizer already
   emits exactly that shape (`selected_repair` + the observed frame values that forced it).

The one experiment that decides whether this repository's largest claim is worth anything:

> **Store-vs-empty, on an external distribution, twice.** T = the 26 valid QuixBugs repairs. Run A: cold store,
> measure pass@1. Run B: after each solved task's operator is admitted, measure pass@1 on the *same* set, then on a
> *fresh* set (Defects4J single-function Python analogues, or a second QuixBugs-adjacent corpus, rotated so no item is
> reused within a month). Require  `Δ = pass@1(B) − pass@1(A) ≥ 1/T` **and zero regressions**.
>
> If Δ = 0, the store is deleted, not deprecated — and with it every memory claim downstream of it.

Predicted Δ, if operators compose: +2 to +4 tasks (the 2-D-DP and structural-recursion classes are *named* classes, so
one admitted operator per class covers several instances). If the prediction is wrong, the honest reading is that
instant learning is a cost law for *re-asking*, not a mechanism for *generalising*, and the plan below shrinks
accordingly. Either outcome is worth more than another pillar.

**What this unlocks that we are underusing (the owner's intuition, made concrete):** instant learning is not a way to
solve unknown problems. It is a way to make *solved* problems free — and therefore to spend 100% of marginal effort
on the identification half. Right now 100% of effort goes into new parts and 0% into the identification policy. The
asymmetry to exploit is: **one admission gate that is external, plus one identification operator that is already
written, turns each external solve into permanent coverage.** That is the flywheel. It has never been connected.

---

## 7. Elon's five steps, applied to this repository (not to the problem in general)

### Step 1 — Question every requirement
The requirement each of 7,103 modules claims to satisfy is "this part exists". The question that survives is:
*does removing it change any factor on an external distribution?* Measured: **5,518 modules are imported by nothing**,
so their measured contribution to `C × R × S` is exactly 0. They cost review bandwidth (924 open items), which is
the binding constraint (cause 6). The requirement to justify from now on is one line:
**"which factor does this move, on which distribution, by how much, measured when?"**

### Step 2 — Delete
| delete | why (measured) | what replaces it |
|---|---|---|
| Competing on greenfield (HumanEval-class) and prose math (GSM8K-class) | `C = 0` on both, mechanism-only ceiling 0.15–0.25 vs frontier 0.95 | nothing. Forfeit the axis. Keep exact CAS as a component. |
| Task-specific template branches (`if "csv"`, `elif "balanced"`, `LRUCache`-only, the 4 mutation families as *the* repair route) | 2/26 vs 19/26 for the template-free engine on identical input | one dispatch to the engine that measures better |
| Receipts as the deliverable | 3,098 receipts; the number they were supposed to move did not exist until today | receipts emitted by the meter |
| "Registered capability" as progress | 462 registered, **18** certified, 0 distribution-level pass rates | 5 measured axes, one number each |
| Counting imports as wiring | the front door imported 139 modules and dispatched to the wrong one | dispatch decided by measured pass@1, per axis |
| Unbounded search | 19% timeouts, 1 OOM, 7.7 s tail on a 1 ms router | hard time + memory budget on every engine, returning best-so-far and the reason it stopped |
| The 5,000-module "surface" as an asset | it is a review tax | declare the runtime to be what the root dispatches to; everything else is a library, not a claim |

### Step 3 — Simplify
One root, three verbs, one number:

```
brain do     <task>      -> contract, candidate, witness, or a refusal naming the missing word
brain learn  <witness>   -> admit an operator only if it survives the exogenous set
brain measure <axis>     -> coverage, reach, soundness, pass@1, p50, $0
```

Everything else in the runtime is reachable only through those three. One envelope
(`outcome | fail_closed_reason | evidence_ref`) at the adapter boundary — 2,573 internal schemas may stay internal,
because a check buys what a rewrite cannot.

### Step 4 — Accelerate
* Every engine: `timeout_s` **and** `mem_mb` as enforced parameters, not hints. A budget that a broad
  `except Exception` can swallow is not a budget (that bug cost the first meter run).
* Router: no fallback above ~10 ms on the default path; the 7 s "harvested surface" branch moves off it.
* Loop period: 31 external repair tasks in **91 s** wall clock including model load. That is the compounding rate.
  Target: the same sweep in <30 s by parallelising across cores, since each item is already isolated in its own child.

### Step 5 — Automate
CI on the meter, with the SEAL conditions, because a check that can be tuned to is a check that will be:
* instances **chosen by the harness**, never by the branch under test;
* the dataset **never in the tree**, rotated (no item reused within a month);
* the branch receives **one bit** — pass/fail on each factor — not the items or the scores;
* any factor drop **rolls the whole state back** to the last accepted commit.
That is the machine-version of the rule this repository keeps learning by hand.

---

## 8. The pre-action math gate (and the plans it killed)

**Gate.** For a candidate action `a` on axis `x`:

```
P_x(a) = C_x(a) × R_x(a) × S_x(a)          measured on D_x, a distribution not in the tree
Adopt a only if   P_x(a) ≥ F_x − ε          (ε = the 95% interval of the sample, not a hope)
             or   Δfactor(a) ≥ δ           for factor-first work, with no other factor falling
Any action that raises S by relaxing the judge is rejected outright (false-claim rate must be 0).
```

Frontier references, with status, because this repository has already been burned by unverifiable vendor numbers:
QuixBugs **0.95–1.00** (published benchmark table, 2026-07-03) · OSWorld 2.0 **0.206 binary** (arXiv 2606.29537,
peer-reviewed) · OSWorld 2.1 **0.443** (vendor leaderboard, contested) · MEME Cascade **0.03** (arXiv 2605.12477,
ICML) · SWE-bench Pro V2 **99.4%** — **rejected as a target** by this tree's own `V43` audit as not credible
(a harder successor scoring above its predecessor's 61%); we do not optimise against a number we do not believe.

| # | candidate action | effort | predicted P | frontier F | verdict |
|---|---|---|---|---|---|
| A1 | dispatch repair to the measured-best engine | 1 day | 0.065 → **0.731** (×11) | 0.95 | **take** — largest ratio in the plan, but not sufficient alone |
| A2 | hard time+memory budgets on every engine | 2 h | P flat; soundness 0.86 → 0.91; timeouts 19% → 0 | — | take (honesty + latency), explicitly not a capability claim |
| A3 | two operator classes: 2-D DP tables; structural recursion | 3–5 days | 0.731 → **0.92** | 0.95 ± 0.09 | **take** — statistical parity, $0, ~1 s |
| A4 | greenfield synthesizer from prose (HumanEval-class) | 4–6 weeks | 0.15–0.25 | 0.95 | **reject** — misses by 70 points; deletes the axis |
| A5 | prose → equation parser (GSM8K-class) | 3–4 weeks | 0.20–0.40 | 0.92 | **reject** — misses by 50+ points |
| A6 | long-horizon CU on OSWorld 2.x, DOM/a11y-first, verification-per-step | 2–3 weeks | C 0.5 × R 0.85 × S 0.80 ≈ **0.34–0.40** | **0.443** | **take** — the only axis where the frontier is low enough to meet, and its failure modes are our strengths |
| A7 | run our dependency memory on a **generated** MEME-spec distribution (DAG episodes, our own verbalisation) | 2–3 days | Cas/Abs **0.9** (mechanism already 36/36 on ours) | 0.03 / 0.01 | **take first** — largest gap-to-effort ratio in the plan; the only place we might be genuinely ahead |
| A8 | store-vs-empty ablation on the external distribution | 1 day (after A1) | Δ ≥ +2 tasks or the store is deleted | — | **take** — decides the largest claim in the tree |

Note what the arithmetic did: it **killed two axes we were actively building engines for** and **promoted a two-day
data task above every engineering task in the repo**, because 0.03 → 0.9 is a bigger, cheaper, more defensible gap than
0.065 → 0.92. That is the whole point of running the gate before writing code.

**Kill criteria, written now so they cannot be renegotiated later:**
* A7: if Cas < 0.5 on the generated distribution, the 36/36 was self-grading and the memory claim is withdrawn.
* A3: if after both operator classes pass@1 < 0.85, the "general synthesizer" claim is false at single-function scale
  and we stop pretending repair is solved.
* A6: if after the first 10 real workflows C < 0.3, DOM-first coverage is wrong and the axis is forfeit.
* A8: if Δ ≤ 0, instant learning is retention-of-re-asking, not generalisation, and the store is deleted.
* Any action: if the external number does not move within one week of the change landing, revert the change.

---

## 9. The plan, in the order the arithmetic puts it

| order | action | number that must move | cost | falsified if |
|---|---|---|---|---|
| 1 | **A7** memory on a MEME-spec generated distribution | Cascade/absence 36/36 (ours) → ≥0.9 on a distribution we did not author | 2–3 d, $0 | < 0.5 |
| 2 | **A1** route repair to `angelic_oe_synthesizer_v1`; **A2** budgets | pass@1 0.065 → 0.73; false claims 8 → 0; timeouts 19% → 0 | 1 d + 2 h, $0 | < 0.5 |
| 3 | **A8** store-vs-empty on the external set | Δ ≥ +2 tasks, 0 regressions | 1 d | Δ ≤ 0 |
| 4 | **A3** 2-D-DP + structural-recursion operator classes | 0.73 → 0.92 | 3–5 d, $0 | < 0.85 |
| 5 | **A6** OSWorld 2.x, 10 workflows first, DOM/a11y-first, verification every step | C × R × S ≥ 0.34 against F = 0.443 | 2–3 w | C < 0.3 on the first 10 |
| 6 | **Step 5 automation** — CI meter, SEAL conditions, rollback | every factor published per PR | 2 d | factors cannot go down |

Everything in this plan is $0, model-free, and measured on data outside the tree. Nothing in it adds a concept. Two of
its six items are *deletions*, and the two largest wins (A7, A1) are **two days and one day of wiring**.

---

## 10. What I did today, and what I did not claim

**Did.** Added the one instrument the tree lacked and ran it: 182 external items across four axes, in a forked child
per item with a time and memory budget; found and fixed my own instrument's first three defects (a swallowed timeout,
a judge that could not read the engine's `selected_repair`, a limit that silently truncated the sample); re-ran the
memory bench (36/36, discrimination 0.833, 4.7 ms); recomputed the fabric (7,103 modules, 4,190 components, 18
certified); and measured the 10× wiring gap that motivates the whole document. Files added:
`canonical/tools/external_capability_meter_v1.py`,
`canonical/verification/EXTERNAL_CAPABILITY_METER_RECEIPT_20261210_V1.json`, this document.

**Did not.** Register a capability. Flip a family. Claim a leaderboard score. Claim that QuixBugs is a real-world
benchmark (it is a saturation case: frontier 0.95–1.0, and it does not correlate with repo-scale repair). Claim that
`0.731` is parity — it is 22 points short with a false-claim rate of 14%, which is exactly why A3 exists and why the
denominator is stated twice. Claim that our memory lead is real against MEME — it is real against *our* generator, and
A7 is the experiment that decides it. Copy any benchmark data into the tree (licences and leakage: datasets stay in
`/tmp`, the meter prints its own fetch lines).

**The single sentence to argue with:** *the repository's capability was never the bottleneck; its acceptance signal
was, and that is now a 91-second command.*

---

## 11. Research appendix — the frontier under unfamiliar names, and where each already lives here

| mechanism (2026) | what it actually does | measured claim | in this tree? |
|---|---|---|---|
| **SEAL** — sealed exogenous acceptance loop ([2607.24300](https://arxiv.org/abs/2607.24300)) | one acceptance signal the agent cannot see or edit; single-bit feedback; rollback on reject | agents' self-scores stay ~1.0 while deployment degrades; SEAL beats unprotected baselines across 6 models, 3 seeds | **no** — this document's §7 Step 5 is its shape |
| **JitRL** — just-in-time RL ([2601.18510](https://arxiv.org/abs/2601.18510)) | frozen weights, non-parametric experience memory, logit modulation = closed-form KL-constrained update | WebArena 51.35% vs 36.3% static; 1/34 the cost of RL fine-tuning | organ exists (`wave41_rung3_proposer_jitrl_continual_flywheel_v1.py`, 38 modules mention it), not on the default path |
| **TTT-E2E** ([VentureBeat, 2026-01](https://venturebeat.com/infrastructure/new-test-time-training-method-lets-ai-keep-learning-without-exploding)) | slide-window attention + a mutable last-25% MLP; compress the stream into weights | matches full attention to 128k; 2.7× faster at 128k; loses needle-in-haystack (compression ≠ recall) | no; and this is the honest argument *for* keeping knowledge external |
| **Traverse / Scout** ([2609.17930](https://arxiv.org/abs/2609.17930)) | first-mistake localisation; 4B verifier beats frontier judges | recovery 30.5%; never self-detects 38.5%; next step 11–14× likelier wrong | partially (`THE_FAILING_RUN_IS_THE_INDEX`, `judge_the_judge`) |
| **CUA-Recovery** ([2610.27645](https://arxiv.org/abs/2610.27645)) | takeover at an erroneous state, 0–25 steps after the root cause | Error-Awareness ≤44%; recovery Pass@3 ≤25.5% | no — and it is the best-shaped target for A6 |
| **OSWorld 2.0 failure anatomy** ([2606.29537](https://arxiv.org/abs/2606.29537)) | 108 workflows, 318 calls, 500 steps | 20.6% binary; failures are lost constraints, mid-task info, guessing instead of asking, skipping verification | adapters exist, 0 episodes run |
| **MEME** ([2605.12477](https://arxiv.org/abs/2605.12477)) | dependency reasoning: cascade, absence, deletion | Cas 0.03 / Abs 0.01 across six systems | **yes** — `swe_kernel/meme_protocol_memory_v1.py`, 36/36 on our generator |
| **QuixBugs saturation** ([summary, 2026-07-03](https://www.emergentmind.com/topics/quixbugs)) | 40 one-function bugs | GPT-o1 40/40; GPT-4o 38/40 | engine exists; front door dispatches elsewhere |

Read together, the literature says one thing this repository has been slow to accept: **the frontier's remaining
weakness is not knowing things, it is noticing that it is wrong.** That is the axis we built for and never measured.
