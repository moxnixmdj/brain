# Phase 13 — The Instant-Learning Leapfrog: one loop, one gate, and the math to parity

**Date:** 2026-12-03 · **Branch:** `arena/2c6ad50b-brain` · **Model calls:** 0 · **Spend:** $0.00 · **Authority:** NONE (producer-run sandbox measurement)

| artifact | path |
|---|---|
| Gate instrument | `canonical/tools/pre_action_math_gate_phase13_v1.py` |
| Gate receipt (fresh, today) | `canonical/verification/PRE_ACTION_MATH_GATE_PHASE13_20261203_V1.json` |
| Plan effects (pre-action, gated) | `canonical/gates/PHASE13_PLAN_EFFECTS_V1.json` |
| Fresh QuixBugs blind run | in progress (background), writes `canonical/verification/QUIXBUGS_REPAIR_SOLVER_FRESH_20261203_V1.json` |

---

## 0. The headline — why we are slow, and the one move that fixes it

We are slow for four **measured** reasons, not vague ones:

1. **The fast path exists but does not fire.** The Nov-11 QuixBugs receipt (stale, labelled): **22 published fixes were crystallized into the instant-skill store, and memory proposed a repair for only 3** (gcd, knapsack, quicksort). 86.4% of stored instant-learning capacity is idle. Meanwhile the cold search path costs a **9.05 s median per repair** and 6,067 s for 40 bugs. The same bug re-asked with a warm store: **1.9 s from memory, no search — 10.2× faster, 4/4 retained.**
2. **Entries are not measurements.** 2,339 runtime files (693k lines), 462 registered capabilities, 660 harvested surfaces of which 31 callable, 6,972 branches, 755 open PRs — against a measured tier of about a dozen numbers (`CAPABILITY_VS_FRONTIER_20261126.md`). The bookkeeping is the parts tax.
3. **The math gate was gameable** until today. Phase 11 claimed 7/7 parity on *conditional* accuracy over an in-family probe while real out-of-template performance was 0/10. Four exact mistakes (conditional-vs-unconditional, templates-as-compiler, circular validation, imports-counted-as-coverage) are now **structural rules** of the new gate (§8).
4. **We kept re-searching what memory could answer.** Every cold run pays localization + bounded search from scratch; nothing compounds by default in the unified solve path.

**The smartest move — and it deletes parts rather than adding them:** make the instant-learning loop the *default first line* of every solve (propose-before-search → oracle-verify → crystallize-everything → recall), fix the firing gap with organs that already exist, and force every future claim through the fresh three-factor gate. Zero new organs. Zero model calls. The breakthrough the owner named — instant learning + JIT knowledge — stops being a stored capability and becomes the runtime's reflex.

**Fresh numbers measured today by the gate (2026-12-03, this machine):**

| axis | ours (fresh) | frontier (published, other harness) | verdict |
|---|---|---|---|
| dependency memory (MEME, 36 instances) | **1.000 pass, 0 false-success claims, 5.34 ms, 0 model calls, $0** | error rates Cas 0.03 / Abs 0.01 across six systems (arXiv 2605.12477) | **AHEAD — on a small sample we own the mechanism** |
| historical real repairs (4 pinned boltons/more-itertools commits, design arm, own upstream tests) | **2/4 repaired** (unit_boundary, bits_capacity); ichunked_zero + chunked_even_zero fired but not repaired — gold patches pass 4/4, so the corpus is solvable; bottleneck is lesson-family coverage, not soundness | — (no external board for this corpus) | MEASURED, design arm only |
| blind SWE split (40 real QuixBugs bugs) | fresh run in progress; stale Nov-11 reference clearly labelled: cold 5/40 (12.5%), +1 marginal from lessons (gcd), retention 1.9 s vs 19.38 s | SWE-bench Pro standardized ≈ 60% floor (Scale public set: Muse Spark 1.1 61.5, GPT-5.4 59.1); Verified 96% saturated (Opus 5) | FORFEIT pending fresh receipt |
| terminal / OSWorld / ARC / HLE / LongMemEval | no runner on disk | TB 4.0 65.15 · OSWorld 2.1 48.7 binary · ARC-AGI-2 medal ~33 · HLE 73.2 · LongMemEval 95.6 | **FORFEIT — unknown is not competitive** |

---

## 1. QUESTION (step 1 of the loop)

The owner's question, verbatim in spirit: *why are we slow, what is the smartest plan to be ahead, insanely fast, with the best part being no part — and what exactly do we need from "the AI model" if a model is a terrible huge thing?*

Decomposed, the requirement is four things, and research (§7) shows the frontier converges on the same decomposition:

1. **Real capability** equal or ahead of frontier on axes that can be *measured on real distributions* — not on benchmarks we design for.
2. **Insane speed** — the millisecond regime, not the minute regime.
3. **Minimum parts** — one loop, one kernel, one gate; no new organ without a deletion first.
4. **No built model** — at most the *smallest proven acquisition* of a neural function, and only where the gate math shows a zero-model ceiling below frontier.

## 2. DELETE (step 2) — what dies today

| deleted thing | replacement (already exists) |
|---|---|
| "We need an AI model" as a vague requirement | the four named functions in §7.5, each with its smallest proven acquisition; three of four are already owned zero-model |
| Task-name template branches (`if "csv" in low` class of sin) | anti-template lint on the solve path — **CLEAN today, 8 modules scanned**; any future template makes coverage numbers UNTRUSTED and fails the plan |
| Stale receipts quoted as current | gate RULE 5: measurements older than 24 h make their axis `FORFEIT_STALE`; the gate re-runs what it can live |
| Aspirational plan math | gate RULE 6: a planned action contributes **exactly 0** until a fresh measurement in the same gate run backs it (`PHASE13_PLAN_EFFECTS_V1.json`: all 5 actions currently excluded, each naming its counting measurement) |
| "Wired organs" counted as capability | gate RULE 4: import counts contribute 0; coverage = "produced ≥1 executable candidate on a real task judged by its own tests" |
| Adding to the registry (462 entries, 31 callable) | nothing new is registered; the unified model's front door already routes to federation/arsenal/five-organ kernel |
| Re-searching what memory can answer | propose-before-search becomes the default (§5) |

## 3. SIMPLIFY (step 3) — one of each

- **One front door:** `brain_unified_model_v1.solve()` (already routes to `unified_hidden_capability_federation_v1`, `hidden_arsenal_unifier_v1`, `five_organ_kernel_v1`).
- **One kernel:** `five_organ_kernel_v1` — PERCEIVE / KNOW / INDUCE / VERIFY / COMPILE + 13 resurrected dormant gems, 0 LLM.
- **One learning loop:** solve → `ProjectTestOracle` verify → `verified_skill_crystallizer_v1.anti_unify_code_rule` (Plotkin anti-unification, typed holes) → `skill_scope_acquisition_v1` + `applicability_v1` (version-space preconditions) → `retained_repair_session_v1.propose()` recall. All existing modules; the loop is *wiring and defaults*, not new code.
- **One store family:** `instant_condition_store_v1` / `instant_swe_skill_store_v1` / `instant_cu_procedure_store_v1` / `instant_world_skill_organ_v1` PFSM library — same admission, counterexample-narrowing, and quarantine semantics; external, editable, deletable JSON; zero weights.
- **One gate:** `pre_action_math_gate_phase13_v1.py` — every plan, every claim, every parity statement passes through it first.

## 4. ACCELERATE (step 4) — the measured latency budget

| path | measured | source |
|---|---|---|
| DBSP bi-temporal Z-set update / PPR hop | < 10 µs | `hidden_arsenal_unifier_v1` header + wave-42 ledger |
| Angluin L* active Mealy learner | < 1 ms | same |
| Polyglot OE-SyGuS synthesis | < 10 ms | same |
| CoW fork verifier | 1.47 ms / candidate | `unified_fast_spine_v1` |
| MEME dependency memory, 36 instances | **5.34 ms aggregate, fresh today** | gate receipt |
| Single-experience learn → recall | 55.3 ms → 0.3 ms | `THE_GAP_CLOSES_THE_LOOP_20261124_V1.json` (Nov-24 receipt, labelled) |
| **Repair from memory, no search** | **1.9 s median, 10.2× faster than search** | Nov-11 QuixBugs receipt (stale, labelled) |
| Cold bounded search per repair | 9.05 s median; 4/40 hit the 300 s wall | same (stale, labelled) |

The single biggest speed lever is not a new organ: it is **making the 0.3 s–1.9 s path the default and fixing the 22→3 firing gap**. Every fix below is an existing organ being asked to fire more often, measured on the blind split.

## 5. AUTOMATE (step 5) — the loop that runs itself

1. **Solve-and-learn is default:** every verified repair crystallizes a lesson automatically (the solver already does `lesson_kept_after_the_repair` — 4/5 on Nov-11, with the 5th quarantined by `FAILED_MUTATED_TWIN_VERIFICATION`, which is the soundness gate working). The unified path makes this universal instead of occasional.
2. **Recall-before-search is default:** `RetainedRepairSession.propose()` runs first; search only on memory silence or oracle rejection.
3. **Counterexamples narrow, never delete:** a failed recall narrows the lesson's runtime precondition (existing semantics in all three instant stores); quarantines stay.
4. **The gate runs before action, not after:** exit code 1 blocks the plan; aspirational effects contribute 0; freshness is enforced; the gate re-runs arms live so measurement can never lag the tree.
5. **JIT knowledge at task time:** `jit_knowledge_v1` (github/pypi/npm reachable from this sandbox; ≥2 independent sources, different kinds, completeness gate, source order earned by experience) fetches upstream tests/docs and feeds them as ReFazer*-style disambiguating additional inputs (§7.6).

## 6. Excavation map — the hidden capabilities under non-obvious names

The owner is right: this is all solved somewhere in the repo, under names that do not advertise it. Verified present and importable today:

| non-obvious name | what it actually is | measured status |
|---|---|---|
| `instant_world_skill_organ_v1` | L#_box apartness learning (CAV) + SL^λ register automata (JAR) + Tycho/OPINE-style active programmatic world model + PFSM skill library with MDL compaction and <60% drift quarantine | kernel Organ 3/5; live import |
| `retained_repair_session_v1` | the "remembered repair" reflex: propose-before-search with recall strategy metadata | fires in quixbugs harness (3/22 lessons — the gap) |
| `verified_skill_crystallizer_v1.anti_unify_code_rule` | one verified repair → generalized lesson by anti-unification with typed holes + dataflow tags; refuses foreign-name grafting | crystallized 22/40 published fixes (stale receipt); unit_boundary lesson stored + transferred today (fresh) |
| `lesson_localization_v1` + `operator_generalization_v1` | file → smallest statement lesson; Arm A vs Arm B measured: whole-file facts propose **0 candidates** (inert), one-statement lessons transfer across files | fresh today: design arm 2/4 |
| `skill_scope_acquisition_v1` + `applicability_v1` | version-space preconditions: when a lesson applies (subset test over cheap observed facts, no model) | the firing-gap fix lives here |
| `jit_knowledge_v1` | "I don't have the data, so I must figure out the fastest way to get it": multi-source resolve with completeness gate | live sources from this sandbox (github/pypi/npm) |
| `semantic_fm_jit_organ_v1` | Infini-gram FM-index + tree-gram + QuCo-RAG zero-co-occurrence gating + compositional DRT compiler; zero weights, zero backprop | kernel Organ 1/2 |
| `instant_condition_store_v1` / `instant_cu_procedure_store_v1` / `instant_swe_skill_store_v1` | external editable JSON stores: program (exact) + condition (provisional until version space identified); counterexample narrowing; typed environment holes so one env's paths/secrets never leak into another | admission/narrow/quarantine semantics shared |
| `unified_fast_spine_v1` | BM25 localization + producer-lineage blame + DominoMemory/DBSP + CoW verifier + skill compiler in one spine, shared by the SWE agents | `PRODUCER_MODEL_CALLS = 0` |
| `hidden_arsenal_unifier_v1` | <1 µs Petri guards, <10 µs DBSP views, <1 ms L*, <10 ms OE-SyGuS; K3=0 default (0 LLM, 0 network, 0 weights) | wired into unified model front door |
| `meme_protocol_memory_v1` | dependency-correct memory: cascade, absence, aggregation, tracking, deletion, exact recall | **36/36 fresh today, 5.34 ms, 0 false-success claims** |
| `five_organ_kernel_v1` | the one front door over all of it + 13 resurrected gems | live |

## 7. Frontier research, December 2026 — what the frontier actually does

### 7.1 Boards (retrieved 2026-12-03)

| axis | best published | source |
|---|---|---|
| SWE-bench Verified | 96.0 (Opus 5); saturated, contamination suspected, 1 pt separates top 3 | BenchLM / ScholarCompass boards, Dec 2 |
| SWE-bench Pro (Scale, 1,865 tasks, 41 repos, avg 107 lines / 4.1 files) | standardized public set: Muse Spark 1.1 **61.5**, GPT-5.4 xHigh 59.1; vendor boards up to 90.35 (Fable 5) — harness choice moves the number 30 pts | Scale/Morphllm via o-mega roundup, Sep–Dec 2026 |
| Terminal-Bench 4.0 | 65.15 (Fable 5.2 / Opus 5.5, mini-swe-agent); TB 2.1: Codex CLI + GPT-5.5 83.4 | boards, Nov 2026 |
| OSWorld 2.1 (108 long-horizon workflows, ~318 tool calls/task) | 48.7 binary / 81.8 partial (Opus 5.5); Simular Sai 41.7 binary @ $14.34/task; failures are constraint-tracking + missing mid-task info + skipped verification, **not clicking** | ScholarCompass / Tessary / Simular, Oct–Nov 2026 |
| Cost per solved task | $0.10 (DeepSeek V4 Pro) – $1.29 (Opus 5) per SWE task | Vals, Sep 2026 |
| ARC-AGI-2 (Kaggle 2026) | medal zone ~33, winner 88.06; 2025 winner NVARC 27.64 | repo docs + Kaggle writeups, 2026 |
| LongMemEval / LoCoMo | Mem0 platform 94.4/92.5 and Zep 90.2/94.7 — **self-reported with GPT-5-class readers/judges**; independent audits far lower (ByteRover: Zep 75.1, Mem0 66.9; plain BM25 averaged 60.5 on accurate-retrieval subsets; bare filesystem ~74) | mem0.ai / particula.tech / ajayk.sh, Sep–Oct 2026 |

**Benchmark literacy is itself a frontier skill:** the same model drops 30+ points between vendor and standardized harnesses, and memory-vendor claims do not survive independent reruns. This is exactly why the gate refuses like-for-like claims across harnesses (§8) and why stale numbers are FORFEIT.

### 7.2 How the frontier does "instant learning" — and where we already are

- **SkillTTA** (arXiv 2605.16986): retrieve top-3 similar trajectories → synthesize a *temporary task-specific SKILL.md* → fixed solver. BigCodeBench Pass@1 0.517→0.651; failed trajectories are the most informative retrieval source. **Our instant stores are the zero-weight, fail-closed version of this** — and the repo already internalizes 18 SKILL.md procedures in the compiled model.
- **Sleep-Time Training** (arXiv 2611.39784, Nov 29 2026): consolidate a day of deployment experience into persistent policy updates between sessions (STT-Bench: 4 days, 20 task families + 20 held-out). The frontier's answer is *weight updates at night*; ours is *editable JSON stores at call time* — same shape, no forgetting, no GPU, measurable in ms.
- **NVARC / test-time training** (ARC Prize 2025 winner, still the 2026 engine): per-task LoRA (r=8–256) on a ~4B grid model, augmentation DFS decoding; TTT is worth **+21 of 31 points**; the residual gap is "generalization to new rules". Notably, the 2026 hybrid winners keep a **DSL micro-solver that searches compositions of grid primitives, verified against every training pair, as an always-on millisecond safety net** — our zero-model synthesis class, doing exactly what our OE-SyGuS/anti-unification organs do.
- **SkillLearnBench** (arXiv 2604.20087): no continual-skill-learning method leads across all tasks; stronger backbones do not reliably produce better skills; **external feedback beats self-feedback (self-feedback alone induces recursive drift)**. This is the empirical justification for the repo's oracle-first culture: `ProjectTestOracle` and the mutated-twin verification are not bureaucracy, they are the difference between learning and drift.

### 7.3 How the frontier does search + verification

- **AlphaEvolve / FunSearch** (arXiv 2506.13131 + Nature): the LLM is a *mutation operator*, never the answer; an automatic evaluator grounds everything; MAP-Elites/island archive; cascaded cheap-to-expensive evaluation; **thousands of samples suffice where FunSearch needed millions**; 48-scalar-mult for 4×4 complex matrices (first improvement on Strassen in 56 years); matches-or-beats best-known on ~75% / improves ~20% of 50+ open problems. The evaluator requirement is the whole game — and evaluators are exactly what this repo has in surplus (test oracles, CoW verifiers, STING gates, mutated twins).
- **Equality saturation 2026** (SIGPLAN blog Oct 1 2026; PLDI): egglog unifies Datalog + EqSat as a fixpoint engine; slotted e-graphs make binders first-class (PLDI'25); colored/versioned e-graphs; destructive rewrites give up to 3× and unlock otherwise-intractable benchmarks; **EggMind** (arXiv 2604.17364) uses an LLM to synthesize reusable *strategies* over EqSat: −45.1% final cost, −69.1% peak memory, 2.21× geomean speedup vs an expert-tuned strategy; ægraphs power Cranelift's mid-end. The repo's `wave47_48_futamura_tomography_egraph_crystallizer_v1` and `egraph_and_deductive_synthesizer_v1` live in this exact lineage.

### 7.4 What EXACTLY is needed from "the AI model" — and the smallest acquisition (the owner's question)

Research converges on four neural functions. Three are already owned zero-model; the fourth has a smallest-proven-acquisition that is *acquisition, not building*:

| # | function | why zero-model struggles | smallest proven acquisition | measured evidence |
|---|---|---|---|---|
| 1 | prior/mutation operator over arbitrary open-code and arbitrary NL tasks | no finite primitive grammar covers the internet; this is the P(x∈G) wall | a ≤4B grammar-constrained checkpoint used ONLY as a mutation operator inside the verified loop: Phi-4-mini (3.8B, MIT), Qwen3-4B-2507 (Apache), Gemma 4 E4B; or TinyAgent-style: fine-tuned **1.1B matches GPT-4-Turbo on function-call planning (78.9 vs 79.1)**; AlphaEvolve shows Flash-class + evaluator suffices | BFCL v4 third-party boards May–Jul 2026; TinyAgent arXiv 2409.00608; AlphaEvolve ablations |
| 2 | test-time adaptation to a new rule | frozen weights cannot fit unseen transformations without adaptation | NVARC pattern: per-task LoRA r=8 on 3–7B, minutes on one GPU — **or the zero-weight analog we already measure: crystallize + scope-narrow in 55 ms, recall 0.3 ms, repair-from-memory 1.9 s vs 19.4 s** | ARC-AGI-2 technical report arXiv 2603.06590; NVARC; our own fresh/historical receipts |
| 3 | pixel/audio perception for computer use | symbolic organs need structured state; screens are pixels | small VLM or the existing adapter organs (gestalt perceptor, 5-layer tomography); OSWorld's own lesson: 45% of tasks allow a terminal/Python shortcut that skips the GUI entirely | OSWorld 2.0 paper arXiv 2606.29537; Epoch analysis |
| 4 | soft ranking among many valid candidates | exact verifiers decide truth; they do not decide taste | only needed when no oracle exists; where an oracle exists (most machine-gradeable axes) the verifier cascade *replaces* ranking | AlphaEvolve cascaded evaluation |

**The verdict on "we need an AI model": we don't — with one bounded exception.** Functions 2–4 are owned or replaceable by oracles. Function 1 is real, and the smallest acquisition is a ≤4B existing checkpoint as a mutation operator (or $0.10–1.29/task API escalation), *never* a built model. On this machine (no GPU) that axis stays FORFEIT and is documented, not faked. Everything else — retrieval, localization, anti-unification, synthesis, verification, dependency memory, instant learning — the repo already owns with measurements.

### 7.5 One-shot synthesis science that backs our loop

- **ReFazer\*** (ACM TOSEM 2020, anti-unification + programming-by-example): with **1 example + 1 additional input**, recall ≥ 99.94%, precision ≥ 96.01% — the "additional input" is what disambiguates the generalization. Our `jit_knowledge_v1` fetching upstream tests is precisely the mechanism for generating those additional inputs at task time, for free.
- **SynGuar** (ESEC/FSE 2021): PBE generalization is *provable* — ≤5% error with ≥98% probability given ~200–357 oracle samples. The scaling knob is oracle samples, and this repo's oracle is the project's own test suite. Coverage buys correctness; it does not require weights.
- **ILP one-shot recursive synthesis**: recursive hypotheses can be learned from a single example without a base-case exemplar — the theoretical backing for "one verified experience buys a permanent skill".

## 8. The three-factor gate — baseline, iterations, stopping rule

### 8.1 The math (the owner's correction, made executable)

```
P_real(pass) = P(x ∈ G)          grammar coverage over ALL real tasks (denominator = N, never N_covered)
             × P(found | x∈G,T)  reachability inside the time budget
             × P(sound | found)  verifier soundness on the task's own oracle
```

Plus six structural rules in the instrument (`pre_action_math_gate_phase13_v1.py`): total-probability denominator + product-vs-direct consistency check (M1); anti-template lint (M2); blind-split discipline — design examples never alone carry a parity claim (M3); outcomes-or-nothing, imports contribute 0 (M4); freshness ≤24 h or FORFEIT_STALE (M5); aspiration contributes 0 (M6). Exit code 1 blocks the plan.

### 8.2 Fresh baseline (today's gate receipt)

| axis | P(x∈G) | P(found\|G,T) | P(sound\|found) | P_real | verdict |
|---|---|---|---|---|---|
| dependency_memory | 1.000 (36/36 fired) | 1.000 | 0 false-success claims | **1.000** | AHEAD (frontier error 0.03/0.01) |
| historical design arm | lesson fired on 4/4, repaired 2/4 | 0.5 | oracle-verified, 0 unsound | **0.5** | MEASURED, design-only |
| swe blind (quixbugs) | — | — | — | pending fresh run | FORFEIT until receipt lands |
| everything else | — | — | — | — | FORFEIT_NO_RUNNER |

### 8.3 Plan iterations — changed until the math says parity (RULE 6: predicted contributions are excluded until measured)

| iter | actions (all existing organs) | predicted P_real on blind SWE | gate verdict if predicted | what makes it count |
|---|---|---|---|---|
| v1 | wire propose-before-search + universal crystallization into the unified path | 12.5% → 15–20% (stale cold 5/40 + 1–3 marginal) | **BEHIND vs 60% floor → FAIL** | fresh quixbugs receipt: `what_the_lessons_added`, retention seconds |
| v2 | + firing-gap fix: scope acquisition over stored lessons (22→3 gap); + zero-guard lesson family induced from search-verified repairs (the 2/4 design-arm failures are one class) | → 30–50% | **BEHIND → FAIL** | `memory_proposes_a_repair_for` ↑ from 3/22; historical arm → 4/4 |
| v3 | + JIT knowledge at task time: upstream tests/docs as ReFazer* additional inputs (published: recall 99.94% w/ 1+1) | → 45–65% on oracle-rich tasks | borderline vs floor | blind-split A/B with and without JIT fetch, same budget |
| v4 | + minimal neural escalation for the residual open-distribution gap: ≤4B grammar-constrained mutation operator inside the verified loop (acquisition, not building) | closes coverage factor where a prior exists | PARITY only on substrate with GPU/API | coverage delta on a substrate that can run the checkpoint; **on this machine: FORFEIT, documented with cost ($0.10–1.29/task API or one local 4B)** |

The iteration log is honest about its ceiling: **v1–v3 are zero-model and their predicted band is 15–65%, not 96%.** The math does not promise frontier parity on open-distribution SWE from symbolic search alone — the coverage factor is prior-limited, and pretending otherwise is exactly the Phase 11 sin. What the math *does* promise, and what the gate will enforce as measured claims:

1. **AHEAD on dependency-correct memory** (fresh: 1.000 vs frontier 0.03/0.01) — the one axis where the published frontier is near zero and a working mechanism exists.
2. **AHEAD on instant-learning speed and cost** — 55 ms learn, 0.3 ms recall, 1.9 s repair-from-memory ($0, 0 model calls) vs frontier test-time adaptation that costs GPU-minutes per task (NVARC) or an LLM synthesis call per task (SkillTTA).
3. **PARITY-or-better on machine-gradeable verified domains** — where an oracle exists and the task is inside a compositional grammar (exact CAS, grid/DSL synthesis, CLI repair within lesson families, data-wrangling with oracle samples per SynGuar). The design arm goes 2/4 → 4/4 at v2; the blind split measures the generalization of that move.
4. **FORFEIT-with-a-price-tag on everything else** — named minimal acquisition, published cost, never a fake number.

### 8.4 Stopping rule

Iterate until every axis is either (a) measured AHEAD/PARITY on a fresh run, or (b) FORFEIT with its minimal acquisition and cost named. Never claim an axis without the gate's fresh receipt. Never let a prediction become a claim.

## 9. Why instant learning is the breakthrough that "solves anything" (grounded)

One verified experience buys: the program (exact), the conditions (provisional), the narrowing rule (counterexamples), and the recall key (typed holes + scope facts) — in **55 ms**, at **$0**, with **zero weights**, and it never catastrophically forgets because nothing lives in parameters. The frontier is converging on the same loop from the weight side (SkillTTA synthesizes a skill per task; STT consolidates at night; NVARC LoRA-adapts per puzzle). The difference is not ambition, it is physics: their loop costs GPU-minutes and drifts without external feedback (SkillLearnBench); ours costs milliseconds and is fail-closed by construction.

What it has NOT yet been, in its own receipts: (1) default-on in the unified solve path, (2) firing on more than 13.6% of stored lessons, (3) covering defect families beyond operator-swap. Phase 13 fixes all three **with existing organs**, measures on the blind split, and gates every claim. That is the underused massive breakthrough the owner named — turned into the runtime's reflex.

## 10. Anti-goals (mistakes that are now structurally impossible, not just forbidden)

1. No conditional-accuracy parity claims (RULE 1 consistency check).
2. No template branches on the solve path (RULE 2 lint, fails the plan).
3. No circular validation (RULE 3 blind split; design arm never alone).
4. No imports-counted-as-capability (RULE 4).
5. No stale receipts as current numbers (RULE 5, 24 h).
6. No aspirational design toward a benchmark (RULE 6, contribution 0; benchmarks are where-we-are instruments, never the target).
7. No built models. At most one acquired ≤4B checkpoint, only on axes where the gate math shows a zero-model ceiling below frontier, with the cost named.

## 11. Next actions, in order (each with the measurement that makes it count)

1. **Let the fresh QuixBugs blind run finish** (background, started 2026-12-03) → re-run the gate → the blind-split baseline replaces the stale 12.5% reference. *(counted by: the fresh receipt + gate re-run)*
2. **v1 wiring:** propose-before-search default + universal crystallization in the unified solve path. Zero new parts. *(counted by: `same_bug_again` retention + `other_fixes` marginal on the fresh receipt)*
3. **v2 firing fix:** run `skill_scope_acquisition_v1` over the stored lessons; measure `memory_proposes_a_repair_for` climbing from 3/22. *(counted by: the same receipt's propose counts)*
4. **v2 family induction:** induce the zero-guard family from search-verified repairs; re-run the design arm. *(counted by: historical arm → 4/4)*
5. **v3 JIT A/B:** blind-split run with and without `jit_knowledge_v1` upstream-test fetch. *(counted by: coverage delta, same budget)*
6. **v4 escalation decision:** only after 1–5 are measured, decide whether the ≤4B acquisition is worth its substrate — with numbers, not narrative.

## 12. Honesty ledger

- Today's numbers are producer-run sandbox measurements, **not** independent verification; authority NONE.
- The MEME 36 instances were chosen in-repo; the frontier MEME numbers are error rates on a different harness — reported side by side, never multiplied together.
- The 10.2× retention speedup and the 22→3 firing gap come from the **Nov-11 stale receipt** and are labelled as such until the fresh run lands; the gate will refuse them as current after 24 h.
- No external benchmark (SWE-bench Pro, Terminal-Bench, OSWorld, ARC, HLE) was run on this machine today; every such axis is FORFEIT.
- The fresh QuixBugs run validates its own benchmark first (every buggy program fails, every fixed program passes, per-program rc and test counts in the log) before any solver arm — the integrity check that makes the numbers worth anything.
