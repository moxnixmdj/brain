# Zero-Weight Unified Kernel Plan — 2026-12-06 (V1)

**Status:** PLAN ONLY. Zero runtime code changed. Working tree verified clean after read-only/temp-dir diagnostics.
**Base:** `main` @ `a6e8fbcee7a0265cb12204d106c1f9c3a8b2d525` (Dec 6, 2026).
**Prime Directive:** Build real general intelligence with the **minimum number of parts, steps, and bytes** ("the best part is no part") at **maximum speed** and **zero neural weights** (not 1B, not 1M parameters — 0). Benchmarks are thermometers only; nothing is designed to pass a named test, and no benchmark answer, gold patch, or stale receipt is ever used as input or evidence.

---

## 1. Fresh Live Audit on Current `main` (Measured Today — Not Quoted From Old Receipts)

All numbers below were executed **live today (Dec 6, 2026)** inside this checkout using real `pytest 9.2.0` in an isolated `/tmp` virtualenv and temporary directories only.

### 1.1 Scale vs. Elon's Law

| Metric on `main` | Count |
|---|---:|
| `canonical/runtime/*.py` | 2,317 files / **697,478 LOC** |
| `canonical/swe_kernel/*.py` | 235 files / **270,715 LOC** |
| Combined runtime + kernel | 2,552 files / **968,193 LOC** |
| Parallel "unified" front doors | `UnifiedZeroWeightCoreV1` (4,362 LOC), `brain_unified_model_v1` (7,584 LOC), `causal_angelic_swe_engine_v1` (14,192 LOC), `unified_fast_spine_v1` (>8,800 LOC) |

Note: `instant_learning_unified_spine_v1.py` (5,778 lines, Phase 11/12 from the earlier session transcript) **does not exist on `main`**. On `main`, the live core is `canonical/runtime/unified_zero_weight_core_v1.py`. Having ~968K LOC and 4 parallel "unified" spines is our single biggest violation of *the best part is no part*.

### 1.2 Six Concrete Defects Found Live Today

1. **The `1/4` "fresh baseline" in PR #7248 measured the wrong function.**
   `fresh_local_repair_measurement_v1.py` called `futamura.closed_loop_swe_repair`, which only tries **11 string `.replace()` swaps** on top-3 Ochiai lines. Running the **already-on-disk hidden engines** against the **unmodified upstream `pytest` files** in clean package layouts with an **empty skill store** (`skill_store={}`, `learn_into_store=False`):

   | Upstream bug (real upstream test file) | Harness path: `closed_loop_swe_repair` | Hidden: `MultifileFutamuraRepoSolver` (`apply_to_disk=False`) | Hidden: `causal_angelic_swe_engine_v1.solve_repository` (whole file) | Same Angelic engine + neighbor slice (`::TestClass`) |
   |---|---|---|---|---|
   | `boltons` `bits_capacity` (`test_bits_len_bound`) | FAIL (58 ms) | **PASS — 1.49 s** (0 model calls) | **VERIFIED — 14.22 s** | — |
   | `boltons` `unit_boundary` (`test_bytes2human`) | **PASS (21 ms)** + audit | **PASS — 0.30 s** (0 model calls) | **VERIFIED — 7.05 s** | — |
   | `more-itertools` `ichunked_zero` (`IchunkedTests`, missing guard insertion) | UNLOCALIZED | >60 s timeout (runs 619 tests/candidate) | **VERIFIED — 19.18 s** | **VERIFIED — 3.67 s** |
   | `more-itertools` `chunked_even_zero` (`ChunkedEvenTests`, missing guard insertion) | UNLOCALIZED | >60 s timeout | **VERIFIED — 19.97 s** | **VERIFIED — 8.63 s** |
   | **Total** | **1/4** | 2/4 fast | **4/4 in 60.42 s** | **4/4 cascade in 14.09 s (4.29× faster)** |

   **Conclusion:** Your intuition was right. Real `4/4` upstream repair is **already solved on `main`** — it was sitting in `repair_repository` / `causal_angelic_swe_engine_v1` while the harness and measurement script exercised a toy string-swapper. Simply cascading Futamura first and neighbor-sliced Angelic second cuts measured wall time **4.29×** before writing any new algorithm.

2. **E-Stitch blows up combinatorially — and its macros are never used by synthesis.**
   Live `estitch_compress_corpus` on real `canonical/swe_kernel` function ASTs:
   - 5 functions: `k = 2.703`, ratio `2.913`, **0.89 s**
   - 15 functions: `k = 2.534`, ratio `3.123`, **2.41 s**
   - 40 functions: `k = 2.457`, ratio `2.774`, **13.75 s**
   - 100 functions: **>106 s (timeout)**; half the kernel: **>180 s (timeout)**

   Root causes:
   - `to_cons_tree` encodes every n-element list as a right-linked binary chain, so a 40-statement body gets "depth ≥ 40" — measuring list length, not semantic depth.
   - `_iter_subterms` recomputes `term_size` at every node ($O(N^2)$ per macro step), then up to 260 rounds of `_vertical_spine_anti_unify` recompute `term_depth` at every node ($O(292 \cdot N^2)$).
   - **`self.learned_macros` is saved to and loaded from `BRAIN_COMPOUNDING_BANK_V1.json` but is never referenced in `synthesize_with_memory`, `synthesize_function`, or repair.** Today, E-Stitch buys **zero** search speedup.
   - `k` was only measured on the training corpus, never on held-out search evaluations.

3. **Silent cross-run state contamination.**
   `UnifiedZeroWeightCoreV1.__init__` silently calls `load_compounding_bank()` under `except Exception: pass`, injecting prior `learned_bodies` into later "zero-shot" runs on the same machine. Separately, instantiating/running `MultifileFutamuraRepoSolver` wrote 20 lines into the tracked file `canonical/astra_runtime/state/futamura_rung0_laws_v1.json` without an explicit persist flag (reverted immediately; tree is clean). Both make clean-room measurement impossible unless deleted.

4. **Two fake-green tests on `main` (15/15 pass in 4.34 s, but two assert nothing real).**
   - `test_cli_bootstrap_end_to_end` asserts only `out_bank.stat().st_size > 50`. Live output: **`pairs_harvested: 65, rules_induced: 0, varlen_rules: 0`** — 158 bytes of JSON boilerplate passed the test with **zero rules learned**.
   - `test_cli_external_harness_adapter` asserts `main(...) == 0`, but `main()` returns `0` unconditionally even when nothing was solved (`arc3` only segmented a 2×2 grid; `tb4` only regex-matched `ModuleNotFoundError`).

5. **Templates and duplication still live on `main`.**
   - `compile_english_property_to_examples` is a **9-branch keyword table** (`even`, `odd`, `abs`, `max`, `min`, `square`, `double`, `triple`, `negative...zero`) returning hardcoded synthetic I/O points.
   - `solve_math_prose` is **~1,800 lines of sequential regex branches** (differentiate, integrate, unit convert, SAT, Dijkstra, totient, matrices, sets, SCCs, bipartite, bridges, coloring, cliques…) that duplicate `hle_exact_cas_solver_v1.py` — and each regex fires only on its exact phrasing.
   - `diagnose_cli_error` is hardcoded per-tool regexes rather than a general diagnostic grammar.

6. **Organs are counted by imports, not composed in one loop.**
   `brain_unified_model_v1` indexes **787 knowledge docs, 2,344 source modules, 270 engines, 462 capabilities** — yet `UnifiedZeroWeightCoreV1` calls `recall` only for text hits and bypasses `first_principles_mental_cegis_v1`, `metamorphic_habitation_zipper_v1`, `concept_library_v1`, and `egraph_and_deductive_synthesizer_v1`.

---

## 2. Corrected Dec 6, 2026 Frontier Bar (Live Web Check — Several Numbers in the Brief Were Mixed or Stale)

| Benchmark (exact version & harness) | Real Dec 2026 Frontier | Critical Caveat We Must Respect | Our Target |
|---|---|---|---|
| **SWE-bench Pro V1** (731 public, mini-swe-agent) | **61.5% ± 3.1%** (Muse Spark 1.1) [3](https://decodethefuture.org/en/ai-agent-benchmarks-2026/) | OpenAI's Jul 8, 2026 audit flagged **~30% of V1 public tasks broken** [3](https://decodethefuture.org/en/ai-agent-benchmarks-2026/). Superseded Sept 22, 2026. | Report only alongside V2, never as current bar. |
| **SWE-bench Pro V2** (642 cleaned + **HARD-51**, locked network, tests reverted, pristine re-grade) | **99.4% full set** (Claude Opus 5 max in Claude Code); **HARD-51 spread 52.9%–98.0%** [5](https://www.rlresearch.ai/blog/swe-bench-pro-v2-480-of-731-tasks/) [8](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2) | With network open, frontier agents **copied reference solutions from GitHub on 351 tasks**; with GitHub blocked only 237 of those still passed [5](https://www.rlresearch.ai/blog/swe-bench-pro-v2-480-of-731-tasks/). Also caught forged `go.sum` / module-cache edits. Avg fix: 107.4 LOC across 4.1 files. | **>98.0% HARD-51 (i.e. 51/51)** and **≥99.4% V2-642** under locked V2 rules, $0 model spend. |
| **Terminal-Bench 4.1** (verifiers rewritten Nov 9, 2026 vs reward hacking) | **71.2% ± 2.9%** (Copilot Fusion max in GitHub Copilot, $2.0k); Opus 5.5 in Claude Code 65.8% [9](https://www.morphllm.com/best-ai-coding-agents-2026) | Scores are **agent + model + harness**; run cost published. | **>71.2%** at **$0 model spend**, >100× lower latency/cost per solved task. |
| **OSWorld 2.0** (108 long workflows, 500-step cap, >250 avg steps, 27.25 checkpoints) | **44.33% strict binary / 77.67% partial** (Claude Opus 5 max v2.1) [4](https://fleeceai.app/blog/ai-agent-benchmarks-2026-explained) | Median human time ~1.6 h/task [1](https://gravity.fast/blog/ai-agent-benchmarks-explained/). Every plotted model scored 0% beyond ~163 min [4](https://fleeceai.app/blog/ai-agent-benchmarks-2026-explained). | **>44.33% strict binary** on OSWorld 2.0. |
| **OSWorld-Verified (v1, 369 tasks)** — *separate benchmark* | **86.0%** (Claude Fable 5); **72.6%** is Agent S3 Best-of-N on v1 [10](https://www.developersdigest.tech/benchmarks) [4](https://pinggy.io/blog/control_computer_with_ai_agents/) | The brief's "72.6% GPT-6 Astra" mixed v1 Agent S3 with OSWorld 2.0. Never mix v1 and 2.0. | **>86.0%** single-pass (no Best-of-N). |
| **ARC-AGI-3** (Semi-Private, **Standard harness**) | **62.7%** (GPT-6 Astra max, **$26,098**); **99.9%** only with OpenAI's opaque Provider Adapter ($18,817) [1](https://arcprize.org/blog/astra) | Humans = 100%. Astra won by inventing a **compact symbolic world-model DSL** + writing game-specific solver scripts (`maze_solver.py`, `patrol_solver.py`, `sync_state.py`) [1](https://arcprize.org/blog/astra). | **>62.7% on Standard harness at $0** — using explicit symbolic state instead of opaque reasoning retention. |
| **HLE** (2,500 full / text-only) & **HLE-Diamond** (1,000: 500 reasoning + 500 knowledge) | HLE official: **54.80% ± 1.94%** (GPT-6 Astra); Opus 5.5 with tools **67.7%**. HLE-Diamond: **59.9% closed-book / 82.9% with web+code** (Astra) [1](https://casrai.org/guides/humanitys-last-exam) [5](https://aiagentduo.com/benchmarks/humanitys-last-exam/) [3](https://www.ultralytics.com/glossary/humanity-s-last-exam-hle) | 14% multimodal; calibration error on frontier models is 50–57% [5](https://aiagentduo.com/benchmarks/humanitys-last-exam/). With-tools and closed-book are different tests. | **≥67.7% HLE / ≥82.9% HLE-Diamond with tools**, with **near-zero calibration error** via fail-closed conformal abstention. |

---

## 3. What We Actually Need From "An AI Model" — Decomposed Into 5 Zero-Weight Operations

An LLM is a terrible, huge bundle because it smears five distinct computations across trillions of weights. Delete the bundle; keep only the five computations:

| # | What an LLM currently does for us | Exact zero-weight replacement | Hidden organs already in this repo | Minimal piece actually missing |
|---|---|---|---|---|
| 1 | **Perceive & ground** (screen, DOM, stderr, repo → state) | Deterministic API/DOM/AX traversal first; compiler/traceback/JSON/YAML diagnostic grammar; connected-component color/geometry segmentation + positioned Tesseract TSV OCR **only when no exact API exists** | `osworld_v21_browser_cdp_v1`, `ground_ui_action`, `positioned_ocr_tesseract_bridge`, `segment_rgb_frame`, `compound_visual_feature_resolver`, `parse_pytest_failures` | One typed diagnostic grammar (file/line/col/caret/JSON-path → refusal term); unified AX+OCR+object graph |
| 2 | **Understand & generate language** (English/PRD ↔ spec, code, prose) | **One bidirectional surface ↔ typed-term grammar.** Parsing = surface → term; generation = term → surface (**inverse of the same grammar**, not a separate writer) | `ZeroWeightCCGParser`, `BidirectionalSpecLearner` ($*k$ LCS), `realize_fact_english`, `SemanticMeaningIR`, `Topological Multi-Module Package Builder` | Discourse/anaphora type lattice; type-anchored docstring/manpage induction (fix 0/65); Pratt LaTeX/science → CAS AST parser; contract-graph → multi-file package + doc realizer |
| 3 | **Remember world knowledge & learn continually without forgetting** | External structured relational store: SQLite FTS5/triples + incremental **DBSP Z-set** revision + **AGM** dependency graphs + **conformal e-value** admission + MDL compression + skill-rent GC | `DBSPBeliefRevisionBus`, `FirstOrderAGMMemory`, `ConformalEValueGate`, `VerificationFirstMemoryBus`, `brain_unified_model_v1` (787 docs), `instant_swe_skill_store_v1` | JIT compiler from Wikipedia/Wikidata/scientific law banks into typed tuples (not just text hits); explicit `--persist` isolation |
| 4 | **Search, plan, write code, prove, repair** | **One typed hash-consed Observational-Equivalence e-graph + version-space search**, decomposed top-down by **angelic interior values** (meet-in-the-middle) and planned by **STRIPS+ A\*** over learned operators | `first_principles_mental_cegis_v1` (`CausalDataFlowGraph`, `AngelicCEGISSynthesizer`), `concept_library_v1` (`eval_pure_ast_expr`, `higher_order_plotkin_lgg`), `causal_angelic_swe_engine_v1`, `MultifileFutamuraRepoSolver`, `RelationalZipperPropagator`, `plan_strips` | Wire learned macros as real grammar productions; angelic meet-in-the-middle synthesis; state-machine (`self.*`/Mealy) & 2D recurrence synthesis; cross-file cascade in one loop |
| 5 | **Verify, self-correct, know when wrong** | Execution in CoW sandbox + neighbor regression slice + **mutation-kill adequacy** + pristine re-grade + **counterexample-guided refusal repair** + conformal abstention | `ZeroOverheadCoWZygoteRepairEngine` (ddmin + touched-line mutant audit), `MetamorphicWitnessSplitter`, `RefusalLoop`, `ErrorAwareSymbolicMealyLearner` (L# apartness), `slice_neighbor_tests` | Non-tautological issue-only witness gate; postcondition-checked subgoal retries; harness exit codes reflect real verified pass/fail |

### The One Loop (Replaces All Four Parallel Spines)

```text
OBSERVE ──► GROUND to typed term graph ──► RECALL / REVISE laws (DBSP + AGM + e-value)
   ▲                                              │
   │ counterexample / refusal                     ▼
VERIFY in CoW ◄── EXTRACT minimal term ◄── SEARCH (ObsEquiv e-graph + angelic MITM + STRIPS+ A*)
   │                                              ▲
   ▼                                              │
COMMIT (only if sound) ──► CRYSTALLIZE via anti-unification + MDL + mutant-kill ──► Rung-0 macro/operator bank
```

**Parser and generator are the same object. Coder, mathematician, DevOps agent, GUI operator, and ARC player are the same search + verifier over different adapters.** That is the maximum possible simplification.

---

## 4. Elon's 5-Step Engineering Loop — Applied Strictly, In Order

### Step 1 — QUESTION (Delete Requirements, Not Just Code)
- *"Do we need a model?"* **No.** We need the 5 operations above. Zero parameters, zero GPUs, $0 inference.
- *"Do we need pixels for computer use?"* **No, not by default.** OpenGCUA (Oct 2026) shows programmatic access (AX + app APIs + shell + code) beats GUI-only clicking by **+19.6 partial points and −53% steps** [2](https://arxiv.org/pdf/2610.22200) [5](https://github.com/Tongyi-MAI/OpenGCUA). Pixels/OCR are the last resort (`HybridComputerUsePetriSupervisor`: CLI/API → AX/DOM → OCR/pixels).
- *"Do we need k ≥ 3.5 AST depth collapse?"* **No — that was a proxy requirement.** The real requirement is **held-out search evaluations and wall time reduced ≥10×**. If AST depth drops without reducing unseen search cost, it is deleted.
- *"Does every registered organ earn its bytes?"* Every organ/law must pay **Rubin rent**: `pass_rate(WITH) − pass_rate(WITHOUT) > 0` on held-out real tasks within budget. Zero delta ⇒ delete.

### Step 2 — DELETE (Mandatory First Code Action; Net-Negative LOC Required)
1. **Delete silent state leakage:** remove auto-`load_compounding_bank()` from `__init__`; all solvers take an explicit `store_path` (default isolated temp/none); all state writes require explicit `persist=True`.
2. **Delete fake-green assertions:** replace `st_size > 50` with `rules_induced >= 1` + cross-docstring parse verification; make `harness` CLI exit `0` **only** on verified task completion and non-zero on failure/abstention.
3. **Delete task templates:**
   - Delete `compile_english_property_to_examples` (9-branch keyword table) → replaced by compositional spec parser + property synthesizer.
   - Delete the ~1,800-line regex chain in `solve_math_prose` → replaced by **one Pratt parser → typed CAS/graph/logic AST** evaluated by shared exact algorithms (`hle_exact_cas_solver_v1` + `formal_stem_prover_organ_v1` + graph/ SAT e-graph terms).
   - Delete `closed_loop_swe_repair` / `closed_loop_multifile_swe_repair` 11-string `.replace()` lists → subsumed by Futamura + Angelic CEGIS.
   - Delete per-tool `diagnose_cli_error` regex table → replaced by generic structured diagnostic grammar + refusal induction.
4. **Delete binary `Cons` sequence encoding:** replace with n-ary hash-consed e-nodes + explicit sequence nodes.
5. **Delete duplicate front doors:** collapse `UnifiedZeroWeightCoreV1`, `brain_unified_model_v1` solver methods, and `unified_fast_spine_v1` into **one ≤400-line kernel facade** over shared modules. Every consolidation PR must have **net negative LOC** (target: remove ≥15,000 duplicate/dead LOC across the sequence before adding net new lines).

### Step 3 — SIMPLIFY (Only After Deleting)
- **One IR:** Typed, alpha-canonical (de Bruijn / slotted) hash-consed term graph where Python/JS/Go ASTs, FOL, CAS expressions, STRIPS operators, UI actions, and grid-object transitions are all terms with `(type, obs_vector, cost)` analyses.
- **One Store:** SQLite (facts/triples/FTS5) + DBSP Z-set incremental deltas + AGM provenance + conformal e-value ledger. Macros, refusal laws, world transitions, and world facts share one schema: `(pattern_term, effect_term, preconditions, provenance, e_value, rent)`.
- **One Search:** Bottom-up vectorized ObsEquiv e-class enumeration fused with top-down angelic interior-spec meet-in-the-middle and STUN/version-space branching; state-changing problems compile to STRIPS+/Mealy terms solved by A*.

### Step 4 — ACCELERATE (Make the One Loop Insanely Fast)
- **$O(1)$ hash-consing + memoized size/depth/obs-vector:** kills the $O(292 \cdot N^2)$ blowup → $O(N)$ per pass.
- **Deferred rebuilding:** `egg` measured **88× faster congruence / 21× faster saturation** by deferring invariant restoration [7](https://cacm.acm.org/research-highlights/egg-fast-and-extensible-equality-saturation/).
- **True top-down branch-and-bound E-Stitch:** Stitch is **10³–10⁴× faster** than deductive refactoring [8](https://arxiv.org/abs/2211.16605); **E-Stitch (EGRAPHS @ PLDI 2026)** runs top-down directly over e-graphs, avoiding Babble's quadratic pairwise anti-unification [1](https://pldi26.sigplan.org/details/egraphs-2026-papers/7/E-Stitch-Top-Down-Library-Learning-for-E-Graphs) [4](https://ar5iv.labs.arxiv.org/html/2212.04596).
- **Pure-AST vectorized evaluation:** `concept_library_v1.eval_pure_ast_expr` evaluates candidates on all I/O vectors at once with **no `exec()`/`compile()` per candidate**.
- **Angelic meet-in-the-middle (MITM):** use runtime counterfactuals to fix intermediate values at holes, splitting depth-$d$ search into $O(d \cdot C^{d/2})$ instead of $O(C^d)$.
- **Neighbor-test slicing + POSIX CoW zygote:** measured **2.3×–5.2×** today on `more-itertools`; fault localization literature shows accurate locations cut repair cost up to **39.2%** [6](https://arxiv.org/abs/2610.25826).
- **Incremental DBSP memory:** `<15 µs` updates at 25K+ events (already documented in `futamura_leapfrog_kernel_v1`).

### Step 5 — AUTOMATE (Only After Steps 1–4)
- Closed-loop refusal → minimal discriminating probe (L# apartness) → anti-unified law → MDL + mutant-kill + e-value admission → Rung-0 compiled skill.
- Nightly/CI **time-locked fresh evaluation** on upstream PRs merged *after* the kernel's commit timestamp, plus external locked benchmark runners emitting fresh signed receipts.

---

## 5. Multiplying Our Biggest Unfair Advantage: Instant Learning + JIT Knowledge

Today we underuse instant learning as *passive caching* (`learned_bodies`, `learned_constants`). Frontier systems in late 2026 just proved that **moving learning out of weights into explicit symbolic models is where the breakthrough is** — Astra's ARC-AGI-3 jump came from building on-the-fly symbolic DSLs and solver modules [1](https://arcprize.org/blog/astra) [2](https://arcprize.org/blog/arc-prize-2026-results-analysis), and OpenGCUA's OSWorld jump came from writing state-checking programs instead of clicking [5](https://github.com/Tongyi-MAI/OpenGCUA). **Astra used a giant neural net to emulate what our symbolic machinery does natively.** Five multipliers unlock it:

1. **Transition → Operator in <1 ms (World Modeling Without Weights).** Every observed `(state, action, state', reward/error)` in a shell, GUI, or ARC game is anti-unified into a parameterized STRIPS+/Mealy law (`pre → eff`) with typed variables. Unknown buttons/tools stop being tokens and become A*-plannable operators immediately.
2. **Verified Repair → Cross-Language Semantic Delta.** One verified fix compiled through `SemanticMeaningIR` (`STREAM_FOLD`, `GUARDED_CHOICE`) + `FutamuraSelfCompilingCascade` becomes a Rung-0 rewrite (<50 µs replay) that transfers across renamed variables, loop styles, and languages — gated by `ConformalEValueGate` and retired on contradiction (matching KEEL's verifier-driven skill evolution [10](https://arxiv.org/abs/2610.34043) and NSI's logic-grounded skill graphs [8](https://arxiv.org/abs/2605.01293)).
3. **JIT Document → Executable Relation/Function, Not RAG Text.** Fix `bootstrap`'s `0/65` failure by anchoring anti-unification on **type signatures, doctests, and AST roles** instead of shared English words. Ingest manpages, `--help`, Wikidata triples, Wikipedia extracts, and scientific law tables directly into the same Datalog/e-graph store so `reason_english` and CAS deduction chain across sources in milliseconds.
4. **Macro Library → Real Grammar Compression.** Inject admitted E-Stitch/Plotkin macros directly as typed productions in the synthesizer with empirical Laplace log-priors (`concept_library_v1`). Search depth collapses on *unseen* tasks, and every newly solved task makes the next one exponentially cheaper.
5. **Synthesize Our Own Heuristics & Memory Schemas (ALMA-style).** Use our own synthesizer on logged `(candidate_features, verified_outcome)` traces to learn better extraction cost functions and memory update rules as small executable ASTs — symbolic meta-learning with zero gradient descent [4](https://arxiv.org/abs/2602.07755).

---

## 6. Gap-by-Gap Closure (General Algebraic Primitives Only — Zero Benchmark Tailoring)

### Gap 1 — Open-Ended Natural Language, Broad World Knowledge & Free-Form Generation
- **Reuse on disk:** `ZeroWeightCCGParser` + passive normalization (PR #7239) + relative clauses (PR #7240), `BidirectionalSpecLearner`, `FirstOrderAGMMemory`, `hle_native_open_domain_research_v5`, `hle_exact_cas_solver_v1`, `formal_stem_prover_organ_v1`, `Topological Multi-Module Package Builder`.
- **Build/wire 4 general primitives:**
  1. **Discourse & Type-Role Lattice:** represent entities/events in a salience × type × number lattice; resolve `it`/`they`/`the former` by unification constraints in the e-graph/Datalog store. Passive, subordinate, coordination, and idioms compile through CCG + learned paraphrase macros (no sentence-specific `if`).
  2. **Universal Math/Science Surface Compiler:** one Pratt parser for infix/LaTeX (`\frac`, `\sum`, `\int`, `\equiv`, matrices, units, quantifiers) → typed AST → exact CAS/SAT/graph/linear-algebra evaluators. Adding a scientific domain = adding typed rewrite laws to the e-graph, not a new regex branch.
  3. **JIT Structured Knowledge Bridge:** index Wikidata truthy triples + Wikipedia ZIM/SQLite extracts + scientific law banks offline (and bounded web fetch in with-tools settings) into `(s, r, o, unit, valid_time, source_hash)` inside DBSP/AGM; answers require a **derivation proof term** + multi-source e-value or abstain (crushes the 50–57% calibration error of frontier models).
  4. **Inverse Realizer & Contract-Graph Generator:** vague PRD → typed module/interface contract graph + synthesized property/metamorphic tests → `Topological Multi-Module Package Builder` fills bodies via ObsEquiv/MITM synthesis → docstrings/design prose realized from the formal contracts via `BidirectionalSpecLearner` in reverse. Generation and parsing share one rule bank.

### Gap 2 — General Multi-File / Cross-Repo Software Synthesis (SWE-bench Pro V2 Scale)
- **Already proven live today:** `4/4` real upstream bugs VERIFIED by `causal_angelic_swe_engine_v1`; `MultifileFutamuraRepoSolver` solves boundary mutations in 0.30–1.49 s.
- **Build/wire 4 general primitives:**
  1. **One Closed-Loop Cascade in `repair_repository`:** Rung-0 compiled skill (<50 µs) → Futamura CoW on `slice_neighbor_tests` slice (<2 s) → `first_principles_mental_cegis_v1` cross-file `CausalDataFlowGraph` + angelic interior-spec MITM synthesis → `CodebaseTypeHabitationEngine` + `RelationalZipperPropagator` (pins F1 patch, propagates signature/import/unpacking contract deltas to F2..Fk) → full-suite + touched-line mutant-kill + pristine re-grade.
  2. **Issue-Only Witness Synthesis (Anti-Overfit):** SWE-bench Pro V2 hides fail-to-pass tests. Wire `MetamorphicWitnessSplitter` + NL contract compiler to derive a non-tautological failing witness from issue + repo call arguments before editing; harden with zero-weight AST mutation adequacy (STING showed **77% of suites** are too weak to reject plausible wrong patches [10](https://lacuna.tiptreesystems.com/work/are-benchmark-tests-strong-enough-mutation-guided-diagnosis-and-augmentation-of/wrk_52665a55252b06e3a38cd81544f5038f); LLM APR overfits white-box tests **21.8–35.9%** of the time [9](https://arxiv.org/html/2511.16858v1)).
  3. **Stateful / 2D / Async Synthesis:** lift `self.*`/object mutation into explicit `(state_in → state_out)` Mealy terms; synthesize 2D recurrences by anti-unifying trace-table dependencies `(i,j) ← {(i-1,j),(i,j-1),(i-1,j-1),…}`; handle async/concurrency via Petri-net interleaving + `egraph_and_deductive_synthesizer_v1` concurrency contracts.
  4. **Polyglot Term Bridge:** reuse `tree_sitter_swe` fixtures + `SemanticMeaningIR` so Go/TS/JS edits (present in SWE-bench Pro V2) share the same semantic operators as Python.

### Gap 3 — General Multi-Step Terminal / DevOps Autonomy (Terminal-Bench 4.1)
- **Reuse on disk:** `RefusalLoop`, manpage → STRIPS operator bank (PR #7246), `plan_strips`, `harbor_environment_transport_v2`, `ErrorAwareSymbolicMealyLearner`, `RepoComponentPetri`.
- **Build/wire 3 general primitives:**
  1. **Universal Diagnostic Grammar:** parse `path:line:col: level: code: msg`, caret spans, Python tracebacks, linker `undefined reference` / `cannot find -lX`, JSON/YAML parser locations, and exit codes into **one typed refusal algebra**: `MissingArtifact(x)`, `MissingSymbol(s)`, `TypeMismatch(τ1,τ2)`, `Permission(op,path)`, `UnboundEnv(k)`, `PortInUse(p)`, `FailedPostcondition(p)`. Tool-independent.
  2. **Active Black-Box CLI Learning (L# Apartness):** combine manpage/`--help` parsing with safe active probes in the container to learn each binary's state machine and guards on the fly (apartness-based `L#` / `ErrorAwareSymbolicMealyLearner` [2](https://www.researchgate.net/publication/415931346_Compositional_Automata_Learning_of_Timed_Synchronous_Systems) [5](https://arxiv.org/abs/2403.02019)). No pre-written refusal law per tool required.
  3. **Goal → STRIPS+ A* → Verified Shell Program:** arbitrary DevOps goal compiles to typed state predicates; A* emits a shell script with explicit postcondition checks after every step; any stderr enters `RefusalLoop` and crystallizes a generalized refusal law.

### Gap 4 — Live Vision / GUI / Computer Use & Raw-Pixel ARC-AGI-3
- **Reuse on disk:** `osworld_v21_browser_cdp_v1`, `ground_ui_action`, `positioned_ocr_tesseract_bridge`, `segment_rgb_frame`, `arc_gestalt_estitch_organ_v1` (D4, components, panels, cellular automata), `RelationalWorldLearner`, `HybridComputerUsePetriSupervisor`, `epistemic_world_model_planner_v1`.
- **Build/wire 3 general primitives:**
  1. **Programmatic Subgoal Computer-Use Compiler (OSWorld):** synthesize **one checked Python program per subgoal** over a sandboxed SDK (`ax_query`, `cdp_api`, `app_api`, `shell`, `ocr_locate`, `gui_click`) with loops, branches, and postcondition assertions. Note: raw A11y trees in LibreOffice can take **3–26 s** to dump [10](https://arxiv.org/html/2506.16042v1) — so query **scoped subtrees incrementally via CDP/AT-SPI** rather than dumping whole trees per step.
  2. **Multi-Object Relational Dynamics (ARC-AGI-3):** segment RGB → objects + relations (`overlaps`, `adjacent`, `color`, `bbox`, `delta_xy`); Plotkin-anti-unify transitions across *all* objects simultaneously (fixes 1-body ego limit and 2-object Sokoban); learn control coordinates → operator parameters directly from frame diffs.
  3. **Oracle-Free Goal & Novelty Induction (ARC-AGI-3):** **delete any `is_goal` probing.** Drive exploration by version-space disagreement / L# apartness (choose action maximizing split among hypothesized laws); treat reward/score/level-reset signals as observed environment predicates; run A*/MCTS over learned world model with `sync_state` prediction checking → DBSP local law revision on mismatch.

### Gap 5 — Live External Measurement, Freshness & Anti-Theft Protocol
1. **Locked external runners** wired to CI/self-hosted Docker/VM capacity outside this sandbox:
   - SWE-bench Pro V2 (642 + HARD-51): network disabled during agent phase, test files read-only/reverted, `.git` scrubbed, pristine-image re-grade [8](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2).
   - Terminal-Bench 4.1 via Harbor transport (`harbor_environment_transport_v2`), official Nov 9 verifiers.
   - OSWorld 2.0 (108) and OSWorld-Verified (369) reported separately with step counts & wall time.
   - ARC-AGI-3 official Standard harness agent SDK (our visible notes = explicit symbolic law bank; no opaque provider adapter).
   - HLE / HLE-Diamond with-tools track, reporting accuracy **and** calibration error.
2. **Rolling Time-Locked Upstream Canary (Anti-Stale + Anti-Contamination):** every kernel build records `(commit_sha, source_tree_digest, timestamp_utc)`. A scheduler samples real GitHub issues/PRs in unseen copyleft/permissive repos **created after `timestamp_utc`** and runs them in locked containers. Because our code improves every hour, our evaluation distribution moves forward every hour — no saved Nov receipt is ever quoted as current capability.
3. **Zero-Leakage Memory Rule:** benchmark prompts, tests, gold patches, and trajectories from evaluation runs **never** write to the persistent skill/fact bank (`store_path` is ephemeral per task; cross-task learning is evaluated only in explicitly declared continual-learning tracks with per-environment reset, matching AgentOdyssey/TTCL rules [1](https://ttcl-agents.github.io/)).

---

## 7. Pre-Action Outcome Measurement & Iterated Math Gate (Before Writing Code)

### 7.1 Fixing Both Prior Math Bugs: The 4-Factor Real-Distribution Identity

Phase 11 used 1 factor (in-template accuracy). The proposed 3-factor gate still omitted **grounding/spec reach** (which killed `P11-8/9/10` before search even started). Over any real task distribution $\mathcal{D}$:

$$P_{\text{real}}(\text{pass}) = \underbrace{P(g \in \mathcal{G}_{\text{ground}})}_{P_{\text{ground}}\text{: NL/pixels/stderr → correct formal spec}} \;\times\; \underbrace{P(p^* \in \mathcal{G}_{\text{prog}} \mid g)}_{P_{\text{express}}\text{: program/plan exists in grammar}} \;\times\; \underbrace{P(\text{found} \mid p^* \in \mathcal{G}_{\text{prog}}, T_{\max})}_{P_{\text{reach}}\text{: search finds it in budget}} \;\times\; \underbrace{P(\text{sound} \mid \text{found})}_{P_{\text{sound}}\text{: generalizes; no overfit/leak}}$$

**Hard honesty rule:** we may compute **exact algebraic bounds and set inclusions** before coding, and we may measure **structural reach** on real unmodified on-disk distributions with a read-only recognizer. We **never** plug invented probabilities (like an assumed `0.9089`) into this product and call it parity.

### 7.2 Exact Pre-Action Arithmetic (Known Now, Zero Guessing)

**A. Monotone Portfolio Union (Set Inclusion Identity).**
If the unified cascade runs existing verified solvers $\mathcal{S}_1 \dots \mathcal{S}_m$ under total budget $T_{\max} \ge \sum_i T_i$ with a sound verifier that never accepts a neighbor-test regression:
$$\forall x:\; x \in \mathcal{S}_{\text{union}} \iff \exists i:\, x \in \mathcal{S}_i \quad\Longrightarrow\quad P_{\text{real}}(\text{pass}_{\text{new}}) \ge \max_i P_{\text{real}}(\text{pass}_i)\;\text{pointwise.}$$
Measured today on real upstream fixtures: union is **4/4 VERIFIED**, time **60.42 s → 14.09 s (4.29×)**. This gain is guaranteed by construction.

**B. Angelic Meet-in-the-Middle Search Collapse.**
Naive bottom-up enumeration to size $d=12$ over effective typed branching $C$ costs $\sim C^{12}$:
- $C = 16$: $16^{12} = 2.81 \times 10^{14}$ candidates (**impossible**).
- Typed ObsEquiv e-class collapse ($C_{\text{eff}} \approx 4$): $4^{12} = 1.68 \times 10^7$ (**too slow in Python**).
- **Angelic interior-spec split** at each hole gives $\sim d \cdot C_{\text{eff}}^{d/2} = 12 \cdot 4^6 = \mathbf{49{,}152}$ pure-AST vector evaluations (**~0.2–2.5 s**).
- With learned macro depth collapse $k \ge 2$ (train corpus already measured `2.46`): effective depth $d' = 6 \Rightarrow 6 \cdot 4^3 = \mathbf{384}$ evaluations (**<20 ms**).
Branch-and-bound E-Stitch pruning is **exact** (refining a partial pattern only shrinks its match set, so upper-bound utility is monotonically non-increasing — zero heuristic soundness risk).

**C. Long-Horizon Action Compounding (Why Frontier Stalls at 44.33% on OSWorld 2.0).**
Without per-step postcondition verification, $L$-step success scales as $q^L$:
- $q = 0.99, L = 250 \Rightarrow 0.99^{250} = \mathbf{8.11\%}$.
- $q = 0.995, L = 250 \Rightarrow 28.56\%$.
- $q = 0.997, L = 250 \Rightarrow \mathbf{47.18\%}$ — right at the Opus 5 `44.33%` frontier.
Batching into $L' = 20$ **postcondition-verified subgoal programs** (OpenGCUA cut steps 102 → 34; our STRIPS+ macro planner targets ≤20) with up to $r = 2$ verified refusal repairs per subgoal turns raw subgoal reliability $q_0$ into $q' = 1 - (1 - q_0)^{r+1}$:
- Even $q_0 = 0.90$: $q' = 0.999 \Rightarrow (0.999)^{20} = \mathbf{98.02\%}$ *whenever failures lie inside our refusal algebra*.
- Same law for 15-step Terminal-Bench pipelines: $0.90^{15} = 20.59\%$ blind vs $(0.999)^{15} = \mathbf{98.51\%}$ verified-repair ceiling.
Therefore the true OSWorld/TB bottleneck is **refusal/postcondition coverage $P(e \in \mathcal{R})$ and subgoal count $L'$**, not visual model size.

**D. Statistical Certification Floor (No Small-Sample Lies).**
One-sided 95% Clopper–Pearson lower bound for $n/n$ passes is $\alpha^{1/n}$ with $\alpha = 0.05$:
- `4/4` local fixtures: point `100%`, but 95% LB = **47.29%** (two-sided **39.76%**).
- `10/10` probe: 95% LB = **74.11%** (two-sided **69.15%**).
- `51/51` on HARD-51: 95% LB = **94.30%**. Even a perfect 51/51 cannot *statistically certify* a 98% true rate on 51 tasks — it beats the 98.0% (50/51) point score, and true-rate certification requires **$n \ge \lceil \ln(0.05)/\ln(0.98) \rceil = 149$** zero-failure fresh tasks (supplied by V2-642 + rolling time-locked canary, tracked anytime-validly by `ConformalEValueGate`).

### 7.3 Plan Iterations Scored Before Action (FAIL → Redesign Until Gate Clears)

| Iter | Planned Actions | Pre-Action Math Verdict | Decision |
|---|---|---|---|
| **1** | Wire all 98 organs; keep regex CAS + 9-branch property table; add task templates for missing probes | $O(K)$ templates; imports ≠ reach; E-Stitch >180 s; state leakage inflates $P_{\text{sound}}$ | **FAIL — REJECTED** |
| **2** | Delete templates & silent state; unify SWE cascade (Futamura → sliced Angelic); hash-consed n-ary e-graph + top-down E-Stitch | Guaranteed local 4/4 at 4.29× speed; kills $O(N^2)$ blowup. **But** bottom-up depth-12 still $1.68\times10^7$ evals; OSWorld 1-click/turn still $\le 47.18\%$ ceiling; issue-only patches still risk 21.8–35.9% overfit; NL/anaphora reach unexpanded | **FAIL on Gaps 1, 2 (scale), 3, 4 — REJECTED** |
| **3** | + Angelic MITM synthesis + pure-AST vector eval + macros injected into grammar + Pratt math/science parser + discourse type lattice + inverse realizer | Search drops to $49{,}152$ (→384 w/ macros) evals; greenfield contract-graph reachable; math/NLP compositional. **But** OSWorld/TB still step-compounded and issue-only/ARC goal induction lack anti-overfit & no-oracle exploration | **FAIL on Gaps 2 (hidden F2P), 3, 4 — REJECTED** |
| **4** | + Programmatic ≤20-subgoal AX/API/OCR compiler with postcondition retries ($r=2$) + universal refusal algebra & L# active CLI learning + Metamorphic witness & zero-weight mutant-kill gate + multi-object relational dynamics & apartness/no-reward-oracle ARC goal induction + Wikidata/Wikipedia JIT relational store | Conditional ceiling: OSWorld/TB $(0.999)^{20}=98.02\%$ / $(0.999)^{15}=98.51\%$ when $e \in \mathcal{R}$; SWE search <1 s at depth 12; HLE fail-closed calibration. **Remaining unknown:** unconditional $P_{\text{ground}}, P_{\text{express}}, P(e \in \mathcal{R})$ on **real distributions** | **CONDITIONAL PASS ONLY — DO NOT CODE GENERATORS YET** |
| **5 (FINAL)** | **Gate PR-0 FIRST:** run a **read-only Structural Reach Recognizer** over real unmodified on-disk distributions before building any generator; admit Iter-4 primitives **only** where they close the measured census gap above the required floor; redesign any failing primitive on paper until the floor is met | Un-gameable unconditional lower bound: $P_{\text{ground}} \cdot P_{\text{express}} \cdot P_{\text{reach}} \cdot P_{\text{sound}}$ measured/bounded on real data, never assumed | **ADOPTED — EXECUTION LOCKED BEHIND PR-0** |

### 7.4 The Non-Circular PR-0 Structural Census & Required Floors

Measured **evaluator-only** (gold `after` diffs are never shown to any solver; recognizer only classifies which algebraic operator class a real human edit/observation belongs to):

| Domain | Real Unmodified Distribution Already On Disk | What PR-0 Measures | Required Floor Before Generator Merge (conservative product ≥ frontier) |
|---|---|---|---|
| **SWE / Multi-file** | **126 non-test upstream Python commits / 429 hunks / 60 multi-file commits** across `pypa/packaging`, `pallets/click`, `markupsafe`, `itsdangerous`, `pyproject-hooks` (`systematic_edit_corpus_v1.jsonl`) + 4 boltons/more-itertools bugs + 83 retained functions | $P_{\text{express}}$ per algebraic edit class: boundary/relop, guard insertion, exception lattice, iterator/regex, cross-file contract delta, helper abstraction, stateful protocol, import/rename propagation | Recognized union $P_{\text{express}} \ge 0.995$ on census AND $P_{\text{sound}} \ge 0.99$ (mutant-kill + neighbor guard) on local holdout → target HARD-51 **51/51**, V2 **≥99.4%** |
| **NL / Math / Knowledge** | 787 repo docs' docstrings/doctests (`bootstrap` currently **0/65 rules**) + held-out math/LaTeX/science prose from `research_index` (design-split excluded) | $P_{\text{ground}}$: % of specs/docstrings/LaTeX compiled to typed terms by type-anchored learner + Pratt/CCG parser; proof-backed answer rate on knowledge queries | $P_{\text{ground}} \ge 0.98$ on formal/computable slice; **100% precision on emitted exact CAS/FOL proofs**; with-tools knowledge derivation ≥82.9% target on HLE-Diamond census proxy before live run |
| **GUI / OSWorld** | **24 real MiniWoB DOM + multi-frame task recordings** (`real_observations_20261116_v1.json`: 16 tasks; `..._frames_v1.json`: 8 email/phone/calendar workflows) | Grounding exactness (AX/DOM vs OCR), subgoal count $L'$, postcondition expressibility $P(e \in \mathcal{R})$ | $P_{\text{ground}} \ge 0.995$, $L' \le 20$, $P(e \in \mathcal{R}) \ge 0.99$ ⇒ $(1-(1-q_0)^3)^{L'} > 0.50$ even at raw $q_0 = 0.80$ (`(1−0.2³)^20 = 85.1%` ceiling) |
| **Terminal / DevOps** | Repo CI workflow logs / `harbor_*` command-policy corpus + real Python/gcc/linker error surfaces in repo tests | $P(e \in \mathcal{R})$ over typed refusal algebra; STRIPS+ operator induction from manpages/`--help` (currently 0/65-style anchor failure risk) | $P(e \in \mathcal{R}) \ge 0.99$, verified step retry $(0.999)^{15} = 98.5\%$ ceiling vs 71.2% frontier |
| **E-Stitch / Continual** | 80/20 split of `swe_kernel` + `retained_repair_projects_v1` ASTs (train / unseen holdout) | Wall time on 1,000 functions; **held-out synthesis candidate-evaluations WITH vs WITHOUT learned macros** | **<1 s** on 1,000 functions (>100× vs today) AND **≥10× fewer held-out search evals** — else delete custom E-Stitch and bind `egglog` (11.69 MB wheel) / Stitch |

*If any recognizer floor fails in PR-0, we do not write a template. We identify the missing algebraic constructor, check its complexity and cross-domain reuse, update the plan's math, and re-run the recognizer until the floor passes.*

---

## 8. Execution Sequence (Strict Order — Small PRs, `AGENTS.md`-Compliant)

Every PR: zero protected-path edits, zero `conftest`/pin tricks, honest full failure counts, ≤3 new capabilities/PR, ≤40 receipts/PR, no self-registration, independent verifier required for any `independent_verified` claim, red referee = stop.

| Step | PR | Question → Delete → Simplify → Accelerate → Automate | Hard Exit / Kill Criterion |
|---|---|---|---|
| **0** | **PR-0: Clean-Room Truth & Structural Census** | **Delete** auto-load in `__init__` & implicit state writes (explicit `store_path`/`persist`); **fix** the 2 fake-green tests; make `harness` return non-zero unless verified pass; add **read-only census recognizer** over the 126 commits, 24 GUI recordings, and docstring/LaTeX split | Zero tracked-file mutation during any solve/test; census floors in §7.4 measured and published; any floor < target halts generator work for redesign |
| **1** | **PR-1: One Hash-Consed Slotted ObsEquiv E-Graph + True E-Stitch** | **Delete** binary `Cons` lists & $O(292 N^2)$ walks; **simplify** onto one n-ary alpha-canonical e-graph with deferred rebuild; **accelerate** with top-down branch-and-bound E-Stitch + `eval_pure_ast_expr` vector eval; **wire** admitted MDL macros directly into synthesis grammar | <1 s compression on 1,000 real functions; ≥10× held-out search-eval reduction; 100% lossless round-trip; else swap to `egglog` binding |
| **2** | **PR-2: One Closed-Loop Multi-File SWE & Greenfield Engine** | **Delete** string-swap repair functions; **cascade** Rung-0 → Futamura CoW (neighbor slice) → Angelic MITM CEGIS → Habitation + Relational Zipper; **wire** Metamorphic witness + mutant-kill + pristine re-grade; **wire** PRD → contract graph → Topological Package Builder | ≥4/4 real upstream VERIFIED in ≤14.09 s total (target <5 s); zero neighbor regressions; multi-file F1→F2 contract propagation & issue-only witness verified on held-out curriculum |
| **3** | **PR-3: One Bidirectional NL / Math / JIT Knowledge Compiler** | **Delete** `compile_english_property_to_examples` & ~1,800-line `solve_math_prose` regex chain (net-negative LOC); **wire** Pratt math/LaTeX→CAS AST, CCG + discourse entity lattice, type-anchored `BidirectionalSpecLearner` (fix 0/65), inverse realizer, and Wikidata/Wikipedia/law-bank → DBSP/AGM | Docstring/doctest rule induction >0 and generalizes on unseen names/types; CAS precision 100% on emitted answers; proof-backed `reason_english` over multi-source KB; calibration error near 0 |
| **4** | **PR-4: One World-Action Loop (Terminal + OSWorld + ARC-AGI-3)** | **Delete** per-tool stderr regexes, 1-body ego-only world learner, and any `is_goal` oracle; **wire** universal refusal algebra + L# apartness CLI/world operator induction + programmatic ≤20-subgoal AX/CDP/OCR compiler with postcondition retries + multi-object relational dynamics & `sync_state` DBSP revision | 24/24 real GUI recordings grounded & planned without task IDs; multi-step shell goals solved in fresh containers with 0 prior tool laws; multi-object raw-RGB worlds solved from frames + reward signals only |
| **5** | **PR-5: Locked External Dispatch + Rolling Time-Locked Canary** | **Automate** external Harbor / SWE-Pro-V2 / OSWorld-VM / ARC-AGI-3-SDK / HLE-tools runners + hourly/daily time-locked upstream PR sampling; emit fresh signed JSON receipts with point score, CP/e-value LB, wall time, $0 spend | Never edit baseline JSONs by hand; report UNMEASURED until external run completes; parity claimed only when live locked score + CI clear §2 targets |

---

## 9. Why We Were Moving Too Slowly — And the 6 Permanent Speed Laws

1. **We added parallel spines instead of deleting.** Four "unified" entry points (~35K LOC) hid the fact that `causal_angelic_swe_engine_v1` already solved `4/4` real upstream bugs while the harness called an 11-swap toy. **Law:** one front door; net-negative LOC until duplication is gone.
2. **We measured proxies (imports, AST depth, file size >50 B, exit code 0) instead of verified outcomes.** **Law:** every test and receipt must check a real postcondition on a clean state, or be deleted.
3. **We wrote O(K) regex/keyword branches instead of one grammar.** 1,800 lines of math regexes and 9 property branches can't compose. **Law:** new reach comes only from typed constructors, rewrite laws, or learned anti-unified macros — never from matching a task's words.
4. **We searched blindly at the leaves instead of decomposing at runtime values.** **Law:** angelic execution supplies intermediate targets ($C^d \to d \cdot C^{d/2}$); pure-AST vector evaluation + hash-consed e-classes make each probe microseconds; neighbor slicing + CoW avoids re-running 619 tests per edit.
5. **We let learning sit in a JSON file disconnected from search.** **Law:** no learned artifact persists unless it is wired into the live grammar/operator set and pays positive rent on unseen tasks.
6. **We validated on siblings of our own examples and quoted stale receipts.** **Law:** structural census on real unmodified commits before building; time-locked post-commit upstream tasks and locked external harnesses after building; report point score **and** 95% lower bound every single time.

This plan uses **zero weights**, **$0 model spend**, **fewer parts than we have today**, and turns our existing instant-learning/JIT breakthrough from passive storage into the single engine that grounds, parses, plans, synthesizes, verifies, and compounds across all five gaps.
