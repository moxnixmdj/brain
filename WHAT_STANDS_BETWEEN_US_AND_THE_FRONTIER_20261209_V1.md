# What stands between us and the frontier — measured 2026-12-09

**Authority: NONE.** This is an audit and a plan. No capability credit, no benchmark row, no
claim of terminal truth. Every number below is either (a) measured in this sandbox today,
(b) measured by this repository's own earlier instruments (cited by file), or (c) published by
a third party (cited by URL). The three are never mixed in one figure.

---

## 0. The three facts that change the picture

### 0.1 The work described in the last conversation is not in this checkout

Branch `arena/3716be46-brain`, base `3462e9a7` ("Phases 0-56 spine … 10 wired organs, 148/148
tests"). Identifiers from the Phase 11/12 discussion resolve to **zero files**:

`instant_learning_unified_spine_v1` · `synthesize_greenfield_from_spec` · `solve_math_symbolic` ·
`explore_and_compile_world` · `solve_terminal_task` · `ingest_english_dialogue` ·
`_gen_tier2f_frangel_control_flow_candidates` · `load_hidden_organ`

So "after the work that you did" cannot be measured here: the 5,778-line spine, the 98-organ
registry and the `7/7` gate are not on disk. The four "mega-engines" do exist as files
(`egraph_and_deductive_synthesizer_v1`, `first_principles_mental_cegis_v1`,
`metamorphic_habitation_zipper_v1`, `concept_library_v1`, `futamura_leapfrog_kernel_v1`).

### 0.2 The repository is 1.23M lines of Python, and the unified runtime reaches 6% of it

| Area | Files | Lines |
|---|---|---|
| `canonical/runtime` | 2,520 | 803,278 |
| `canonical/swe_kernel` (a second, parallel runtime) | 244 | 275,085 |
| `canonical/tools` | 395 | 148,851 |
| **Total** | **3,159** | **1,227,214** |

Measured by import graph (static + `importlib` strings):

* From the seven modules that call themselves unified front doors (`unified_zero_weight_core_v1`,
  `brain_unified_model_v1`, `unified_hidden_capability_federation_v1`,
  `frontier_seven_moves_runtime_v1`, `universal_epistemic_kernel_v1`, `creature_runtime_v1`,
  `inverted_flywheel_core_v1`): **158 of 2,520 modules reachable**; 2,362 unreachable.
* 1,337 modules are imported by another runtime module; 2,064 are imported by *some test*
  (the test suite is the real consumer); **289 are referenced by no code at all** (37,513 lines).
* 26 file families have ≥5 versions. `r2_direct_end_to_end_adequacy` ×21,
  `osworld_v21_brain_subject` ×19, `universal_verified_adaptive_solver` ×12.
* 10,937 JSON receipts (governance 27 MB, verification 45 MB); the "unified model" is a
  14.4 MB JSON **routing index** (462 capabilities, 270 engines, 7,471 research rows), not a
  runtime. Its own non-claim says so: `COVERAGE_IS_NOT_CAPABILITY`.
* 549 root-level markdown documents, 7.1 MB.
* `canonical/astra_runtime`: 57 `.py` files totalling 286 lines — data, not a runtime.

The repository's own honest gates are red on `main`'s tree, measured today (pytest 9.2.0,
no conftest, no pins):

```
test_p0_p1_honest_blind_gate_v1.py     7 passed, 2 failed
test_p2_p5_generalization_gate_v1.py   6 passed, 2 failed
```

Real failures among them: `reason_english(...)` returns `None` on a coreference/quantifier
probe; **`chunked_even_zero` (a real more-itertools upstream fix) → `no_patch_found` after 100
candidates**. The other two are `repair_mode` label assertions. So the "4/4 real upstream
fixes" claim is **3/4 at best** on this tree.

Machine: **2 vCPU, 3 GB RAM**, Python 3.11.2, no pytest preinstalled, no LLM endpoint reachable
(GitHub Copilot/Models routes 404; token carries no scopes). Anything that needs a GPU is not
on the critical path; that is a design constraint, not an obstacle.

### 0.3 The most important measurement in the project was already made — and buried

`canonical/corpus/` (a directory nobody would search for "the result") contains, from
2026-11-23…26, an execution-gated corpus of real fix commits **and the measurements that
settle the central question**. Verbatim, from `wider_task_set_20261124_V1.json`:

> v35_reported: 3 solved of 8 — on_a_wider_set: 0 solved of 28.
> "The 8-task set was used to design the operators. Two of the three solves in it were reached
> after watching those exact tasks fail and adding an operator for them. On 20 tasks never used
> for design, the same operators solve nothing. **V35's 3/8 is a fit to the tasks it was built on,
> not a capability estimate. The shrinkage is the measurement, and it is the most important
> number in this round.**"

And from `corpus_bounds_20261125_V1.json` / `fix_vocabulary_taxonomy_20261124_V1.json`
(28 real fail-to-pass tasks, 667 changed sites):

| Measured quantity | Value |
|---|---|
| Achieved solves, 40 candidates/task, 1,040 candidates screened | **0 / 28** |
| Ceiling of the substitution operator family (all sites substitutable) | **0.036** |
| Tasks reachable by a single substitution | **0 / 28** |
| Fix operations that are ADD / REPLACE / DELETE | **482 / 118 / 67** |
| Tasks needing a function that does not exist in the file | **11 / 28 (39%)** |
| Added statements whose shape already occurs in the file | 32.3% |
| Tasks with **no** source frame in the traceback | 24 / 28 (85.7%) |
| File-level localisation top-1 / line-level top-1 | 17 / 28 vs **1 / 28** |
| Coverage narrowing by running the failing test | 21,288 → 2,847 lines (−86.6%), touches a fix line on 25/28 |
| Blind minimal-edit search, 60 candidates: ceiling subset / known-solvable calibration | **0 / 6** and **0 / 3** |
| Corpus usability: 89 mined "tasks" → genuine fail-to-pass | **12 (13.5%)**; 23 collection-only, 54 pass on the parent |

Two more buried verdicts: `source_reachability_20261124_V1.json` — *"making the solver
addressable did not make it able; discovery and ability are separate components"* (the unified
model's source index could not even see `swe_kernel`'s 204 modules; after the fix the solve rate
was unchanged at 0). `prompt_claim_audit_20261125_V1.json` — 9 claimed commit hashes do not
resolve, 6 claimed figures unverified.

**This is the answer to "why are we moving too slowly": the decisive number (0/28, ceiling 3.6%,
shrinkage from 3/8 to 0/28) was measured on 24–26 November, and the project responded by adding
26 more file families instead of changing the architecture.**

---

## 1. The frontier, December 2026 (published; read the caveats)

| Capability | Frontier today | Source |
|---|---|---|
| Fresh real bug-fixing, pass@1 | **62.3–64.5%** (SWE-rebench window 15 May–1 Jul 2026, 111 tasks / 65 repos; Fable 5 64.5, Grok 4.5 63.8, Opus 5 63.4, GLM-5.2 62.9, GPT-5.6 Sol 62.3) | [codepress](https://codepress.dev/benchmarks/swe-rebench), [wpnews](https://wpnews.pro/news/frontier-coding-models-are-two-points-apart-costs-arent) |
| Same, pass@5 | **74.8–81.1%** | same |
| SWE-bench Pro (1,865 tasks; V2 = 642 tasks, 11 repos) | 57–69% (SEAL-standardised ≈59%); 80.3% claim suspended since 12 Jun 2026 | [Scale](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2), [byteiota](https://byteiota.com/swe-bench-pro-coding-agent-benchmark/) |
| SWE-bench Verified | **abandoned** 23 Feb 2026: 59.4% of hardest failed tests broken; every frontier model had seen the solutions | [startrise](https://www.startrise.io/blog/llm-coding-benchmarks/) |
| Verifier quality on Pro | 8.5% false accepts, 24% false rejects (32% combined) before audit | [niteagent](https://niteagent.com/blog/swe-bench-reckoning-2026/) |
| Scaffold sensitivity | same weights, different frameworks: **42%–78%**; 17 tasks apart on 731 | [byteiota](https://byteiota.com/swe-bench-pro-coding-agent-benchmark/) |
| Terminal-Bench 4.0 | 59.6% (GPT-6 Astra) | [kharshit](https://kharshit.github.io/blog/frontier-ai-models-evaluation-benchmarks/) |
| OSWorld 2.0 | 72.6% (GPT-6 Astra); 86.1% on OSWorld-Verified (Qwen3.8-Max) | same, [o-mega](https://o-mega.ai/articles/the-best-ai-agent-evals-and-benchmarks-full-2025-guide) |
| HLE (text-only, independent run) | 61.4% (Claude Opus 5.5) | [o-mega ledger](https://o-mega.ai/articles/top-50-ai-model-evals-full-list-of-benchmarks-october-2025) |
| ARC-AGI-3 | 0.51% at launch (Mar) → 30.2% verified (Jul) → 62.7% standard harness (Sep); harness claims >30.2% unverified | [capitalandcompute](https://capitalandcompute.net/ai-benchmarks/arc-agi-3/) |

Four facts about the frontier that decide our architecture:

1. **The scaffold does most of the work.** Same weights, 42–78%. The leverage is outside the model.
2. **Verification is worth 13–17 points.** pass@1 62–64% → pass@5 75–81% on fresh tasks; an
   oracle verifier at k=3 lifts 75.5 → 82.2 on SWE-bench Verified
   ([SWE-VERIFIER](https://arxiv.org/pdf/2610.30284)); Best-of-N with a verifier adds +9.5 on
   SWE-bench Lite, and oracle pass@N reaches 98.9% on Terminal-Bench
   ([LLM-as-a-Verifier](https://arxivsignals.io/papers/2607.05391)).
3. **Verified skill libraries are worth 13–40 points.** GAIA 52.3 → 66.0, HLE 17.9 → 38.7
   ([Memento-Skills](https://venturebeat.com/orchestration/new-framework-lets-ai-agents-rewrite-their-own-skills-without-retraining-the));
   ALFWorld 77.6 → 95.3, WebShop 66.1 → 85.9 ([Skill-V](https://arxiv.org/html/2610.11781v1));
   +40.5 pp over no-skill on SkillsBench ([CoEvoSkills](https://arxiv.org/html/2604.01687v3));
   self-created skills beat human-authored, 85.2 vs 81.2 ([MUSE-Autoskill](https://arxiv.org/abs/2605.27366)).
4. **The state is often symbolic, so perception is not the hard part.** ARC-AGI-3 frames are
   64×64 grids of integers 0–15 ([paper](https://arxiv.org/pdf/2603.24621)); a from-scratch,
   zero-weight graph explorer reports the best public Kaggle score (0.19) on the track where API
   models are forbidden and the metric is completion × efficiency
   ([repo](https://github.com/KarlaRoChi/ARC-Prize-2026---ARC-AGI-3)). On OSWorld, an
   accessibility tree more than doubles weak-model success versus screenshots, and element-ID
   clicks triple it ([Greptile](https://www.greptile.com/blog/trex-computer-use), [OSWorld](https://www.snackonai.com/p/osworld-s-hardest-baseline-to-beat-is-an-agent-that-gives-up)).

5. **Zero-weight symbolic search is not the frontier on static ARC either — and this is measured
   by strangers.** Four independent 2026 Kaggle entries report, on the 120 public ARC-AGI-2
   evaluation tasks: 0/167 outputs ([arcagi2](https://github.com/Zhiyilang/arcagi2)), 1/120
   ([symbolic-synthesis](https://github.com/joyboseroy/arc-agi2-symbolic-synthesis)), 2/172
   ([object-dsl](https://github.com/lenyabloko/arc2-object-dsl)), 0.0%
   ([solver](https://github.com/algilani2008/arc-agi-2-solver)). The winning recipe on ARC is
   *test-time training of a small language model on the task's own examples, with augmentation
   and voting* — i.e. instant learning, but with a learned model that adapts, not a zero-weight
   program search. That is the single most important correction to "we already solved instant
   learning": the zero-weight form has a measured ceiling of ~2% there, the adaptive-model form
   is the frontier.

6. **Continual learning in 2026 is memory in token space, consolidated offline, then distilled.**
   Letta: memory models trained with memory-native RL, "agents that carry their memory across
   model generations" ([Letta](https://www.letta.com/blog/towards-agents-that-learn/));
   Anthropic: dreaming/replay over session logs lifts graded criteria 13% → 48% as sessions scale
   2 → 128, and a wiki plus search beats search alone 54% → 61% while saving ~20k tokens per
   question ([Anthropic](https://www.anthropic.com/research/components-of-agent-memory));
   sleep-time compute cuts test-time compute ~5× for a given accuracy on reasoning
   pre-computation, but *loses* at high budgets on its one agentic case
   ([review](https://mnemoverse.com/docs/library/agent-memory-consolidation)).

7. **The scaffold can be 100 lines.** mini-swe-agent: a while loop, one template, bash as the
   only tool, a linear message list — and results in the same range as systems three orders of
   magnitude larger ([harness study](https://arxiv.org/html/2609.00006v1)). The proposer
   scaffold we need is therefore ~100–300 lines, not a framework.

Small models are real but not tiny: 1.7B → 43.4% SWE-bench Verified
([LFM3](https://www.bodegaone.ai/local-llms)); ~3B active → 67.5–69.7% Verified, 73% with a 4B
value model reranking ([Orchard](https://www.microsoft.com/en-us/research/blog/orchard-an-open-framework-for-scalable-agentic-ai/));
Qwen3-Coder-Next (3B active) >70% Verified ([Qwen](https://qwen.ai/blog?id=qwen3-coder-next)).

---

## 2. A real instrument, built today: the fresh stream

`fresh_stream/` (3 files, ~700 lines) mines bug-fix commits from live GitHub and gates them the
way SWE-bench Pro V2 does:

* commits merged **2026-09-01 → 2026-12-08** (latest is yesterday), 27 pure-Python repos;
* base = parent-commit tarball (**no `.git`** — the "git log" cheat that cost Opus 4.7 ten points
  is structurally impossible);
* test patch applied, source not; **two-sided gate**: fail-to-pass must fail on the empty patch
  and pass on the gold patch, and a pass-to-pass sample must pass on both;
* **the solver sees only half of the fail-to-pass tests; the grade uses all of them** — so a
  patch that fits the visible tests is caught, and P(sound | found) is measured, not assumed;
* grade is external: the patch is applied to a fresh worktree and run with the repo's own venv.

It also fixes the defect the November corpus had (86% unusable tasks) by construction, and it is
the reason no number in this repository can ever be stale again: the benchmark is always last
month's commits.

**First result on it** (the repo's current zero-weight engine,
`causal_angelic_swe_engine_v1.solve_repository`, 25 candidates/task, no model calls):

| Quantity (zero-weight engine, 25 candidates/task, 2 vCPU) | Value |
|---|---|
| Tasks graded | 38 of 63 admitted (the remaining 25 were still running; `scorecard.py` prints the current N) |
| **Passed the external grade (held-out fail-to-pass tests included)** | **6 (15.8%)** |
| Engine claimed a verified fix | 9 (23.7%) |
| **P(sound \| found)** — engine-verified patches the grade rejects | **6 / 9 = 66.7%** |
| P(visible tests \| found) | 9 / 9 = 100% — the engine is exactly as sound as the tests it is shown |
| Localisation: gold file in top-5 / gold line ±3 in top-5 | 94.7% / 47.4% |
| Median wall clock per task | 68 s (range 5–510 s) |
| Model calls / stored parameters / spend | 0 / 0 / $0 |

Solved: 3 more-itertools, 2 pypa/packaging, 1 Suor/funcy. Rejected after the engine called them
verified: `more-itertools__def2dabea8`, `more-itertools__fbd55137fe`, `jquast__wcwidth__c0dc90b25e`
— each passes the tests the engine was shown and fails the ones it was not.


Patch-shape census of the gold fixes (what a generator must be able to express):

| Gold patch shape (63 tasks) | Share |
|---|---|
| tiny (≤2 changed lines) | 3 (4.8%) |
| in-place rewrite of existing statements | 21 (33.3%) |
| mostly added lines | 24 (38.1%) |
| new function or class | 9 (14.3%) |
| mixed | 6 (9.5%) |

**52% of real fresh fixes are additive** and only 4.8% are the one-line edits that a mutation
grammar is built for. This is the same shape the November corpus measured independently
(482 of 667 fix operations were ADD).


The engine's own verification is **not sound on multi-test tasks**: on
`more-itertools__def2dabea8` it returned `VERIFIED` after passing the 2 visible tests, and the
grade failed on the 2 held-out ones. That is a general defect (a verifier that only knows the
tests it was handed) and it is now measured instead of assumed.

---

## 3. The gaps, each with its evidence

| # | Gap | Evidence |
|---|---|---|
| G1 | **No learned proposer.** Real fixes are additive and semantic; the hand-written grammar cannot express them. | 482/667 fix operations are ADD; 39% of tasks need a new function; substitution ceiling 0.036; 0/28 achieved (Nov); `0/10` out-of-template (Phase 11) |
| G2 | **No unified runtime.** | 158/2,520 reachable; 1.23M LOC; 26 versioned families; the "unified model" is a routing index |
| G3 | **No trusted instrument until today.** | all benchmark receipts stale (Nov 11–13) or contaminated (Verified); November corpus 13.5% usable |
| G4 | **Instant learning as built has a measured transfer ceiling of zero on real fixes, and its verification is unsound.** | leave-one-out skill transfer **0 / 63**; 21.9% of fixes admissible as skills; the store learns from the solver's own "verified" fixes, and the held-out split shows a fix can be verified and wrong; no learning-curve measurement existed anywhere in the repo |
| G5 | **Line-level localisation is unsolved.** | file top-1 17/28 vs line top-1 1/28; even with the right file the line is reached in 5/16 |
| G6 | **Verifier soundness is not engineered.** | Pro's verifier 32% error; our engine accepted a patch that fails held-out tests |
| G7 | **No environment bridges.** | OSWorld/TB need a desktop/container; ARC-AGI-3 needs the game files (not reachable from this sandbox: `arc-agi-3`/`arcengine` are not on PyPI) |
| G8 | **Open-domain knowledge (HLE) has no zero-weight path.** | frontier 61.4% is a knowledge model; accept the dependency or drop the claim |
| G9 | **Speed.** The kernel is 1–2 orders of magnitude too slow for "insanely fast". | 68 s median per task for only 25 candidates (up to 510 s); a frontier scaffold runs hundreds of turns in minutes. Each candidate is re-verified by a full pytest process. CoW-fork, in-process candidate evaluation is the fix and must be measured before it is kept. |

---

## 4. What is already here under non-obvious names — and what it is really worth

| Module | What it actually is | Verdict |
|---|---|---|
| `causal_angelic_swe_engine_v1` (14,192 lines) | Ochiai spectrum + traceback localisation, angelic execution probes, observational-equivalence synthesis, skill store; clean entry `solve_repository(repo, test_targets, skill_store=…)` | **The only module that has run on real fresh tasks.** Critical path. |
| `instant_swe_skill_store_v1` | anti-unification of one verified fix into an AST skill with typed holes; refute/narrow on counterexamples | the real "instant learning" primitive; unmeasured on a real stream |
| `universal_epistemic_kernel_v1` (6,049) | sense → epistemic diff → acquire only the delta → execute & verify in isolation → generalise into typed morphisms | general loop for unknown environments; dormant |
| `futamura_leapfrog_kernel_v1` (3,744) | conformal e-value gate, DBSP belief revision, Mealy-machine learning, CoW zygote repair | several real algorithms, none on the critical path |
| `instant_world_skill_organ_v1` (1,178) | active automata learning (apartness + register automata), induced grid-world model, PFSM skill library | **exactly the ARC-AGI-3 machinery**; dormant |
| `environment_learning_v1` (452) + `transfer_learning_v1` (967) | learn an action model by probing, shortest plan; replay last time's plan as a hypothesis | the smallest, cleanest general learners in the repo; dormant |
| `polyglot_cst_skill_inducer_v1` (816) | one experience → portable skill across 8 languages, alpha-canonicalised, round-trip verified | real; dormant |
| `backward_witness_synthesizer_v1`, `oe_sygus_synthesizer_v1` | inverse semantics from expected outputs; bottom-up observational equivalence + EUSolver predicates | real, narrow (expression level) |
| `_zw_symbolic_math.py` (3,685) | Pratt parser, exact symbolic diff/integrate/simplify | real CAS; dormant |
| `arc_gestalt_estitch_organ_v1` | grid object extraction + transform library + E-Stitch macros | ARC-AGI-1/2 solver; dormant |
| `epistemic_spec_synthesizer_v1` (8,624) | greenfield spec → code with a self-generated adversarial oracle | **template library** (named tasks: FEAL attack, gcode reader, Raman fit…). Delete. |
| `unified_hidden_capability_federation_v1` (7,491) | loader that "wires" hidden organs | the organ-wiring pattern: counts imports, not coverage. Delete. |
| `canonical/swe_kernel/` (275K lines) | a second SWE runtime (angelic CEGIS, causal trace→skill compiler, BM25 localiser…) | unmeasured, duplicative |
| `canonical/corpus/` | the real-fix corpus **and the decisive measurements** | keep; it is the memory of what was already tried |

Net: about ten modules (~25K lines) carry general algorithms. The other ~1.2M lines are
templates, duplicates, or bookkeeping.

---

## 5. What we need from an AI model — exactly, and the cheapest way to get each

**One function.** Everything else is zero-weight.

```python
propose(ctx: {
    goal_text: str,                       # issue / commit message / instruction
    files: list[(path, bytes)],           # localised region +- context
    failing_tests: list[{name, traceback, expected, actual}],
    passing_tests: list[str],
    skills: list[Skill],                  # falsifiable skills from the store
}) -> list[Edit]                          # ranked candidates, file + span + replacement
```

| Function | Needed? | Cheapest correct source |
|---|---|---|
| Propose edits / actions given a verified context | **yes** | now: one frontier API call with a typed schema. Later: a 1–3B-active policy distilled from our own verified stream. |
| Rank candidates (search order) | yes, but tiny | a 10⁴–10⁶-parameter ranker trained on the stream's (candidate, outcome) pairs — trainable on 2 CPUs. This is the learned part we can own at "millions of parameters". |
| Perceive pixels | **no** | accessibility tree + element IDs (OSWorld), 64×64 integer grids (ARC-AGI-3). Delete the pixel model. |
| Parse English into a contract | only for open-domain text | the same API call; the verifier rejects ill-formed contracts, so hallucination is contained. |
| World knowledge (HLE) | yes | API only. No zero-weight path exists; do not spend a minute on it. |

The proposal function is the *only* place where a large model is needed, and it is needed
because real fixes are additive and semantic (G1) — not because search is hard. The minimal
model is therefore not a knowledge model but a **policy over verified contexts**, trained by
rejection sampling against our own test verifier. That is the "least of everything" model, and
the stream is its training set.

---

## 5b. Why we move slowly — measured, not guessed

1. **The loop adds, never deletes.** 1.23M lines; 26 families with ≥5 versions; 289 modules no
   code references. A "phase" is a new file plus receipts, so complexity grows linearly while
   capability does not.
2. **The decisive measurement existed and was ignored.** 0/28, ceiling 3.6%, and "3/8 was a fit
   to the tasks it was built on" were written on 24–26 November (§0.3). The response was 26 more
   file families. This is the single largest cause.
3. **There was no instrument, so progress was circular.** Every number was a saved receipt or a
   test the author had just written; the first non-circular probe scored 0/10. The stream built
   today ends that.
4. **The feedback loop is days, not minutes.** The honest baseline is an 11,525-case suite run;
   pytest was not even installed on this machine; 2 vCPUs.
5. **Bookkeeping outweighs capability.** 10,937 JSON receipts (72 MB in governance and
   verification alone) versus one engine that has run on a real fresh task.
6. **No single front door works.** Seven "unified" front doors reach 6% of the runtime; the
   unified model is a routing index whose own non-claim is `COVERAGE_IS_NOT_CAPABILITY`.

The fix is not "work harder": it is one loop, one store, one instrument, one proposer, and a
delete-first rule — so that the time from an idea to a measured number is minutes.

---

## 6. The plan — Elon's loop, deletions first

**Question.** What must be true for this to be the most advanced intelligence with the fewest
parts? Answer: a closed loop that turns a stream of real tasks into *verified, falsifiable
skills*, whose pass rate rises and whose oracle cost falls with stream position. The unit of
progress is verified skill acquisition per CPU-second — not files, organs, phases or receipts.

**Delete.**
1. Quarantine (one reversible commit) every module not on the measured path: ~2,300 runtime
   modules, all of `swe_kernel`, the template libraries, the federation loader. Nothing is
   deleted until the stream has run for 30 days without it.
2. Delete the receipt economy for capability work: no new JSON receipts; the number is the output.
3. Delete the pixel/perception path; delete HLE from the parity claim.

**Simplify.** Four parts, one loop:
`localise (spectrum + value-differential) → propose (skills, then oracle) → verify (two-sided tests + self-generated discriminators) → learn (anti-unify into falsifiable skills)`.
One store (content-addressed, versioned, editable). One instrument (`fresh_stream`).

**Accelerate.** The full measurement is one command and under an hour on 2 vCPUs; a single task
is ~30 s. CoW-fork candidate evaluation is the next step (the engine already has a zygote) and
should buy ~10× candidates/second; measure it before keeping it.

**Automate.** The stream re-mines itself weekly from new commits. Every claim in every PR is a
delta on that stream. Stale numbers become structurally impossible.

---

## 7. The math gate — unconditional, non-circular, and it rejects the plans we have been running

For any solver S on the fresh stream, with an external two-sided verifier V (including held-out
tests):

```
P_real(S) = passed / N            (unconditional; refusals count as failures)
          = P(x ∈ G_S) · P(found | x ∈ G_S, budget) · P(sound | found)      (diagnostic only)
```

`P(x ∈ G_S)` is not observable; the proxies are the gold-patch shape census and the
localisation hit rate, and both are *upper bounds* on coverage. They are never used as the
headline.

| Plan iteration | Predicted P_real on fresh real tasks | Verdict |
|---|---|---|
| **1. Zero-weight only, grow the organ set** (what the repo has been doing) | measured today: **15.8%** (6/38, measured above); the repo's own bound: ceiling 0.036 for substitutions, 0/28 achieved, 39% of tasks need new code | **FAIL** by ~50 points. Not a budget problem: a vocabulary problem. |
| **2. Zero-weight + deeper search / more operators** | ≤ 0.35 (share of non-additive fixes) × ~0.5 (search) ≈ 0.15–0.20, and only with heroic engineering | **FAIL**: still ~45 points below frontier. The census says additive fixes dominate; blind search already measured 0/6 and 0/3 on calibration. |
| **3. Hybrid: one learned proposer (API) + the zero-weight kernel** | k=1, empty store, no extra context ⇒ **exactly the frontier scaffold** (containment). With k=5 and a test verifier ⇒ pass@5 = **0.75–0.81** vs frontier pass@1 **0.62–0.645** on the nearest public fresh distribution. Plus skills (published +13…+40 pp elsewhere; unmeasured here). | **PASS**: ≥ frontier by containment, +13–17 pp from verification alone. |
| **4. Hybrid now + distill the proposer from the verified stream** | parity requires the distilled policy to match the oracle on the uncovered part; not provable today, measurable on the same stream | research programme; the stream is its data generator |

**What must be true for iteration 3** (each is checkable, none is assumed):
A1 an oracle endpoint exists (not in this sandbox); A2 the verifier selects (measured by the
held-out split); A3 the extra localisation context does not hurt (measured by cell 1 below);
A4 our stream is not harder for the oracle than SWE-rebench (measured by cell 1).

**The experiment that turns the derivation into a measurement** — four cells, same oracle, same
stream, ~5× the cost of one pass:

| | store empty | store warm |
|---|---|---|
| k = 1 | frontier baseline on *our* stream (tests A3, A4) | skill value at k=1 |
| k = 5 | verification value (expect ≈ pass@5) | full system |

**Kill criteria** (so the gate can never fool us again):
* hybrid k=1 below the frontier scaffold on the same stream → the kernel's context hurts; delete it.
* pass@5 with our verifier ≈ pass@1 → the verifier is not selecting; fix the verifier before anything else.
* skill-store delta not positive (p<0.1) after N tasks → the instant-learning design is dead; redesign before scaling.
* distilled 3B policy < 0.8 × oracle pass@1 on the covered part → distillation at that size is not viable; stay on the API.

---

## 8. Instant learning: the thesis, the experiment, and what would make it a breakthrough

The belief is right in principle and unproven in practice. What the literature says is now
strong: verified skill libraries add 13–40 points on agentic benchmarks (§1.3), and
test-time policy optimisation without gradients is the exact closed-form solution of
KL-constrained policy improvement ([JitRL](https://arxiv.org/abs/2601.18510)) — i.e. "learning
without weight updates" is a theorem, not a hope.

**Measured today, on 63 real fresh fixes, leave-one-out** (`fresh_stream/skill_transfer.py`;
for each task a store is built from the gold fixes of every *other* task, then the repository's
own proposer is asked for candidates at the task's changed region):

| Quantity | Value |
|---|---|
| Real fixes the store can abstract into a skill at all | **21.9%** |
| Tasks whose changed region the store can represent (fails closed on multi-hunk) | **33 / 63** |
| Tasks where the store proposes anything at the gold site | **13 / 63** |
| Tasks whose gold edit is produced by a skill learned from other tasks | **0 / 63** |

So the *implementation* of instant learning in this repository has a measured transfer ceiling
of zero on real fixes. The *idea* is not refuted: the published gains come from skill libraries
whose skills are written and revised by a language model, with an applicability judge, over
text — not from alpha-canonical AST patterns with required hole traits. And on ARC the winning
form of instant learning is test-time training of a small model (§1.5). The honest reading:
**instant learning is real when the adapting component is a learned model and the skill is a
falsifiable contract; it is not real when the skill is a syntactic pattern.**

What would make it a *breakthrough here*, in order of leverage:

1. **Skills must be falsifiable contracts, not patterns.** Precondition + transformation + the
   test that verified it + a held-out test. A skill that misfires is narrowed by the
   counterexample. This is what makes a store a policy you can unit-test — unlike weights.
2. **The store must be the proposer's cache.** Oracle calls happen only on store misses, so the
   north-star metric is **oracle calls per solve**, alongside pass rate. If the store works, that
   number falls while pass rate rises. That is the "most capability with the least model" curve,
   and it is the honest meaning of "the best part is no part".
3. **The stream is the data flywheel.** Every verified solve is a free training pair for both
   the store (non-parametric) and the ranker/proposer (parametric). The verifier is free; the
   data is unlimited; the only cost is the oracle call on a miss.
4. **Adapt the model at test time, not only the store.** The ARC evidence says the largest
   "instant" gain comes from fine-tuning a small model on the task's own examples with
   augmentation, then voting. The zero-weight analogue is program synthesis over a DSL — which
   four independent teams measured at ~2% on ARC-AGI-2. Budget for the learned version.
5. **The skill must transfer across levels/environments**, not just across files. In
   ARC-AGI-3-style worlds the same transition rule recurs across levels; that is where a
   PFSM/automaton skill library (already in the repo, dormant) can beat per-level search.

The experiment that proves or kills the store's value on real tasks: run the stream twice —
store reset per task vs store carried — and plot pass rate and oracle calls against stream
position. With the zero-weight proposer the store can only help through its own solves, so the
first run is a floor:

| Arm | n | passed | engine-verified | P(sound \| found) |
|---|---|---|---|---|
| store reset per task | 38 | 6 (15.8%) | 9 | 66.7% |
| store carried along the stream | 12 (the run was OOM-killed on a 3 GB box) | 2 | 4 | 50% |
| paired overlap | 6 | reset 1, carried 1 | — | — |

Six paired tasks cannot show a transfer effect, and there is no reason to run more: the
leave-one-out ceiling above (0/63, with gold fixes as skills) bounds what the carried store can
add, because the carried store is a subset of that. The honest statement is **"no measurable
transfer; the ceiling measurement says the design cannot transfer as built."**


---

## 9. What to do now

1. **Land `fresh_stream/` and run it weekly.** It is the instrument; without it every future
   number is a guess. (Done; needs your acceptance of the new top-level directory.)
2. **Wire the proposer.** ≤300 lines: a ReAct loop (bash + edit + test) around one API call with
   the typed `propose` schema, feeding the existing verifier. This single change moves the
   system from **15.8%** (6/38, measured above) to ≥ frontier pass@1 by containment, and to pass@5 with
   verification. Nothing else on this list has that magnitude.
3. **Run the four-cell experiment** (§7) where an API key exists. It converts the parity
   argument into a measurement and tells us whether the kernel helps or hurts.
4. **Quarantine the 1.2M lines** that no measured task touches. One commit, reversible.
5. **Fix the two measured zero-weight defects with general mechanisms**, validated only on a
   design split of the stream (the rest stays blind):
   a. *value-differential localisation* — the parse task localised the right file and the wrong
      line because the faulty statement is also executed by passing tests; spectrum cannot see
      it, a value trace can;
   b. *self-generated discriminating tests* — the engine verified a patch that fails held-out
      tests; a solver must generate its own counterexamples, not trust the tests it was given.
6. **Make the store falsifiable and measure the curve** (§8). The leave-one-out ceiling is 0/63
   today, so the redesign is the work: skills as contracts with preconditions and held-out
   tests, written and revised by the proposer, with an applicability judge — not alpha-canonical
   AST patterns. Then run the two-arm stream experiment and plot oracle calls per solve.
7. **ARC-AGI-3: wire the three dormant learners** (`environment_learning_v1`,
   `transfer_learning_v1`, `instant_world_skill_organ_v1` — 2,600 lines total) into one loop and
   run the 25 public games where the internet is open. This is the one benchmark family where a
   zero-weight system is already at the public frontier, because the state is symbolic.
8. **Stop**: writing receipts for capability work; adding organs; new "phase" files; quoting
   saved benchmark JSON; designing anything against a test you can see.

---

## 10. Reproduce

```bash
python3 -m venv /home/user/venv && /home/user/venv/bin/pip install pytest
# 1. mine fresh tasks (two-sided gate; writes outside the repo)
FRESH_STREAM_DATA=/home/user/fresh_stream_data /home/user/venv/bin/python fresh_stream/harvest.py --since 2026-09-01T00:00:00Z
# 2. run the repository's zero-weight engine, externally graded, held-out tests included
/home/user/venv/bin/python fresh_stream/run_engine.py --arm reset     --max-candidates 25
/home/user/venv/bin/python fresh_stream/run_engine.py --arm learning --max-candidates 25
# 3. the scorecard, and the instant-learning ceiling
/home/user/venv/bin/python fresh_stream/scorecard.py
/home/user/venv/bin/python fresh_stream/skill_transfer.py
```

## 11. What this audit could not measure here, stated plainly

* **No oracle exists in this sandbox.** The hybrid arm (§7, iteration 3) is therefore a
  derivation from published numbers plus a containment argument, not a measurement. The
  four-cell experiment is the missing measurement and needs one API key.
* **ARC-AGI-3, OSWorld and Terminal-Bench cannot run here.** `arc-agi-3`/`arcengine` are not on
  PyPI and the game files are off the allow-list; there is no desktop or container.
* **The stream is a specific distribution**: pure-Python repositories, commits since
  2026-09-01, ≤60 changed source lines, tests that run in a plain venv, and the "issue" is the
  commit message. It is fresh and execution-gated, but it is not SWE-bench Pro; comparisons to
  Pro or SWE-rebench are to different distributions and are labelled as such everywhere.
* **The engine baseline is one configuration** (25 candidates, 45 s test timeout, held-out
  split). A larger budget raises P(found) and is worth measuring; it cannot change the coverage
  bound in §0.3.
* **`canonical/corpus/swe_verified_issue_text_20261124_V1.json` holds issue text for 80
  SWE-bench Verified instances.** That is contaminated benchmark data. It was not used for
  anything here and must not be used for capability claims.
