# The engine was already at the frontier and the loop was missing

**2026-12-02 · branch `arena/8c33d34a-brain` · base `d925f5bc`**
**Instrument `canonical/tools/real_distribution_gate_v1.py` · receipt `canonical/verification/REAL_DISTRIBUTION_GATE_20261202_V1.json`**
**Model calls 0 · parameters stored 0 · incremental spend $0**

---

## 0. First, a correction to the record this round was handed

The brief described `canonical/runtime/instant_learning_unified_spine_v1.py` (5,778 lines), Phase 11
and Phase 12 probes, `P11-*` receipts, a `42/92` organ-wiring count, and four upstream commits.

**None of it exists in this repository.** Not on this branch, not on `main`, not in any ref, not in
the 1.6 MB patch file at the root. `git log --all -- canonical/runtime/instant_learning_unified_spine_v1.py`
is empty; `grep -rl "P11-"` returns nothing. Whatever produced those numbers did not land here, so
none of them may be used as a baseline, and none were.

What *is* here is 1,723,246 lines of Python (2,503 files in `canonical/runtime`, 243 in
`canonical/swe_kernel`, 3,053 test files), a compiled `brain_unified_model_v1` artifact reporting
462 capabilities / 270 engines / 2,342 indexed modules, and 3,199 verification receipts.

## 1. What the machine can actually do, measured today

Every row is an unmodified public benchmark, run in this sandbox, scored by the benchmark's own
tests. Gold solutions are never loaded into a solver (`canonical_solution` and `code` are dropped
at load; the file digests are in the receipt).

| arm | distribution | n | pass | 95% CI | median | cost |
|---|---|---|---|---|---|---|
| shipped router (`UnifiedModel.solve`, AUTO) | 5 trivial goals | 5 | **0** | [0.0, 43.4] | 0.00 s | $0 |
| one loop (new, 5 families) | the same 5 goals | 5 | **1** | [3.6, 62.4] | 0.001 s | $0 |
| **repair** (angelic execution + OE) | **QuixBugs Python** | **40** | **40 (100%)** | **[91.2, 100.0]** | **1.29 s** | $0 |
| synthesis (bottom-up OE) | MBPP, scored on a **held-out** 3rd assert | 974 | 174 (17.9%) | [15.6, 20.4] | 0.28 s | $0 |
| synthesis (bottom-up OE) | HumanEval, scored on hidden tests | 164 | 11 (6.7%) | [3.8, 11.6] | 0.29 s | $0 |

The repair row was re-scored independently: the patched file was written into a clean directory and
the **official pytest runner** was executed with this repository not importable. **40 of 40 pass.**
Diffs are 1–2 lines. No code path in either repair engine references `correct_python_programs` or
`.benchmarks`.

The router's refusals are the whole story of the 0/5:

| goal | verdict |
|---|---|
| "Create a Python function that adds two numbers" | routes to `python.source.add_function.v1`, then `CAPABILITY_INPUTS_MISSING: body, params, symbol, …` — **it needs the answer as an input** |
| "What is 17 multiplied by 23?" | `GOAL_NOT_REPRESENTED_IN_MODEL__FAIL_CLOSED` |
| "What is the capital of France?" | `GOAL_NOT_REPRESENTED_IN_MODEL__FAIL_CLOSED` |

The unified model is a bag-of-words router over pre-written, fully-parameterised operations. It
cannot multiply two numbers, and its own status block says so: `source_index_is_addressable_not_executable: true`.

## 2. The diagnosis is a product of three factors, and the bottleneck is not the one we assumed

$$P(\text{pass}) = \underbrace{C}_{\text{contract}} \times \underbrace{R}_{\text{reach}} \times \underbrace{S}_{\text{soundness}}$$

| family | C | R given C | S given R | product | measured |
|---|---|---|---|---|---|
| MBPP synthesis | 0.993 | 0.454 | 0.396 | 0.179 | 0.179 |
| HumanEval synthesis | 0.421 | 0.435 | 0.367 | 0.067 | 0.067 |
| QuixBugs repair | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

Repair is perfect **because the contract is complete**: the failing test *is* the specification, so
angelic execution can compute the value the program must produce, and the sentinel proves the patch.

Synthesis fails **because a partial contract cannot rank**. With two examples the enumerator finds
439 programs that fit; 174 of them are right. The 265 wrong ones are not search failures — they are
*equally consistent* with the evidence. The decisive measurement:

| examples in the contract (HumanEval) | tasks | reach | sound | **S / R** |
|---|---|---|---|---|
| 1 | 69 | 42 | 5 | **0.119** |
| 2 | 51 | 26 | 5 | **0.192** |
| 3 | 20 | 15 | 2 | **0.133** |

**Soundness does not move with the size of the contract.** Asking the user for more examples is not
the lever. What is missing is a *prior over programs* — a way to prefer the intended program among
the many that fit. That is precisely the one thing a learned model supplies and no amount of
symbolic machinery does.

## 3. Elon's five steps, applied to this tree

**Question.** Do we need 462 capabilities, 270 engines and 2,342 modules? The requirement is one
sentence: *turn a goal into a verified answer, fast, at $0.* The 462 capabilities are pre-written
answers to questions nobody asks in that form — which is why the router needs the answer as an input.

**Delete.** Reclassify, do not rewrite: 1.7 M lines stop being *runtime parts* and become **search
corpus** — data the retriever may read, not code the runtime executes. Delete every "wired organ"
count from every report (it counts imports, not coverage). Delete the aspirational demo that prints
`DEMONSTRATION COMPLETE` after `FAIL__RAW_GOAL_COMPILATION_GAP`. A part that does not move a gate
number is not part of the system.

**Simplify.** One loop, five families, chosen by the only thing that matters — what contract the
goal carries:

```
repair      program + failing test        -> angelic execution + OE      (measured 40/40)
synthesize  signature + I/O examples      -> bottom-up observational eq. (measured 17.9% / 6.7%)
compute     arithmetic expression         -> exact evaluation           (measured, 1 ms)
recall      contract already verified     -> the store                   (measured 24,193x)
refuse      anything else                 -> name the missing contract
```

**Accelerate.** The verifier is the fast path and the proposer is the slow path, so every verified
result is stored. Measured on `quixbugs/bitcount`: **5.907 s → 0.00024 s = 24,193×**. That is the
entire content of "instant learning" that is real today, and it is a lookup, not a claim.

**Automate.** The gate runs on unmodified public data and multiplies the three factors. A claim
that is not a gate row does not exist.

## 4. What we actually need from "the AI model" — exactly, and the cheapest source

The tree is verifier-rich and generator-poor. A frontier model supplies eight things; seven are
already here or free.

| # | what a model gives us | cheapest source | status here |
|---|---|---|---|
| 1 | **a prior over programs** (which fitting program is intended) | **download** an open 1B code model; no training | **MISSING — this is the bottleneck** |
| 2 | verification (does it run, does it pass) | execute it | have it, measured |
| 3 | repair given a failing test | angelic execution + OE | have it, 40/40 |
| 4 | search over a program space | bottom-up OE enumeration | have it |
| 5 | memory of what worked | verified-skill store | have it, 24,193× |
| 6 | retrieval over code/docs | BM25 + trigram + FTS5 | have it, 0.00–0.13 s — returns documents, not answers |
| 7 | planning over a world model | STRIPS + A* | have it, unmeasured on real tasks |
| 8 | NL → formal contract | **same model as #1** | missing, and it is the same part |

**One part, used twice** (proposer + ranker), closes items 1 and 8. That is the whole shopping list.

## 5. The plan, and the pre-action math that decides it

### The law the plan is built on

With a proposer whose single sample satisfies *both* the public contract and the hidden test with
probability $q$, and $k$ samples, a verifier that accepts only contract-passing samples gives

$$P(\text{pass}) = 1 - (1-q)^k$$

This is the only reason a small proposer can reach a frontier number, and the literature agrees:
verifier-guided search adds ~30 points over repeated sampling (VerMCTS), and an agentic
verifier loop turned 11.6% pass@1 into 92.7% verified (AxDafny). **It requires a ranker** — with a
2-example contract and no prior, the wrong candidates outnumber the right ones, which is exactly
the 39.6% we measured.

### Iteration 1 of the plan — "build more symbolic engines"

Rejected by the math before any code: the synthesis gap is 72–89 points, the contract is not the
lever (§2), and the missing factor is a prior. More enumerators cannot supply it. **Delete this plan.**

### Iteration 2 — "train our own model"

Rejected by cost, not by principle: training a model that beats a 96% frontier on SWE-bench Verified
is a multi-month, multi-GPU programme. Meanwhile an Apache-2.0 **1B** model already reports 76% on
HumanEval and a 3B reports 80.2% LiveCodeBench pass@1. **Delete this plan.**

### Iteration 3 — the plan that survives the math

| slice | action | gate (must be met, on unmodified data) | projected | verdict |
|---|---|---|---|---|
| **0** ✅ | the instrument; the loop; honest baseline | — | done today | — |
| **1** | repair at repo scale: same engine, real repos, real failing tests | QuixBugs 100% must survive multi-file, multi-fault | 15–30% on real repos (this tree's own Django receipt: 44% of tasks never get a candidate) | **FAIL vs frontier 96%** — and the loss is *finding*, not repairing |
| **2** | **buy the proposer**: one open 1B code model behind the loop's `Proposer`; keep our verifier | MBPP held-out ≥ 60% (from 17.9%); HumanEval ≥ 70% (from 6.7%) | $q \approx 0.6$ at $k=1$; at $k=20$ with a likelihood ranker, 85–95% | **parity on both, at ~1/100 the parameters** — *not executable in this sandbox: huggingface.co is blocked* |
| **3** | skill library on top: every verified solve becomes a retrievable skill | lift on a *related* stream | external evidence: +13.7 pp GAIA, +20.8 pp HLE from skill reuse alone | **ahead on cost and latency on the stream already seen** |
| **4** | interactive exploration (ARC-AGI-3 shape) | beat the frontier's **<1%** | frontier: Gemini 3.1 Pro 0.37%, GPT-5.4 0.26%, Opus 4.6 0.25%; humans 100% | **the only place a symbolic system can be ahead** — *not measurable here: the environments need the ARC API* |

## 6. The verdict, stated without decoration

* **Equal to the frontier today, on one family:** repair with a test oracle — 40/40, independently
  re-scored, 1.29 s median, $0. The frontier is also ~100% here. We are equal on accuracy and ahead
  on cost, latency and provability.
* **Ahead of the frontier today, on one axis:** the *repeat* stream. A solved contract costs 0.24 ms
  forever. No frontier model has this; it re-solves from scratch. This is real and it is measured —
  and it is **not** a benchmark score, and must never be quoted as one.
* **Behind the frontier, by 72–89 points, on synthesis from examples.** The cause is measured, not
  guessed: a prior over programs. One downloaded 1B model closes it, with our verifier doing the
  work. No training.
* **Behind the frontier by a chasm on open-ended work** (HLE 54.8%, SWE-bench Pro 61.5%,
  Terminal-Bench 4.0 64.8%, OSWorld ~40–72%). This tree's own receipts: 5/231 Django, 1/37 MiniWoB.
  **No plan iteration makes a zero-parameter system reach those numbers, and I will not write one
  that claims it.** The only honest route is slices 2 and 3 — a general proposer plus a skill library,
  which is exactly what the external results describe.
* **The one place the frontier is near zero is interactive exploration**, where the frontier scores
  under 1% and humans 100%. That is this tree's home turf — exploration, goal inference, world
  models, planning — and it is the only target where "ahead" is a low bar. It is also the target
  this sandbox cannot measure.

## 7. What was built, and how to run it

```
canonical/tools/real_distribution_gate_v1.py     the instrument: 3 factors, Wilson CI, no gold
canonical/runtime/one_loop_v1.py                 the loop: 5 families, no new algorithm
canonical/verification/REAL_DISTRIBUTION_GATE_20261202_V1.json   today's receipt
```

```
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install pytest     # QuixBugs' own runner
/tmp/venv/bin/python canonical/tools/real_distribution_gate_v1.py \
    --receipt canonical/verification/REAL_DISTRIBUTION_GATE_20261202_V1.json
python3 canonical/runtime/one_loop_v1.py "What is 17 multiplied by 23?"
```

Benchmarks are fetched from GitHub into `.benchmarks/` (already gitignored: "Third-party benchmark
clones … Never part of the project"): `openai/human-eval`, `jkoppel/QuixBugs`, `fchollet/ARC-AGI`,
`google-research/google-research/mbpp`, `openai/grade-school-math`.

## 8. What this round did not do

* It did not run SWE-bench, OSWorld, Terminal-Bench, HLE or ARC-AGI-3: their substrates (Docker
  images, a VM, the ARC API) are not reachable from this sandbox. Their frontier numbers are quoted
  from published leaderboards and are labelled as such.
* It did not download a model: `huggingface.co` is blocked here. Slice 2 needs that host allowed, or
  the weights supplied.
* It did not delete the 1.7 M lines. It reclassified them: they are corpus until a gate row says
  otherwise. Deleting them is a governance decision for the owner, not a unilateral one.
* It did not claim anything about the Phase 11/12 numbers, because the artefacts are not in this tree.
