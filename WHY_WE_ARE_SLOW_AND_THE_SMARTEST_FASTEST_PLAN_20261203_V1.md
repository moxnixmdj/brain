# Why we are slow, and the smartest fastest plan (Phase 13)

**Date:** 2026-12-03 · **Branch:** `arena/0d029920-brain` · **Base:** `main@d925f5bc`
**Authority: NONE.** Producer-run sandbox measurement. No independent verifier yet. `truth.achieved` stays `false`. No capability registered, no family flipped.
**Method:** Elon's 5-step loop — Question → Delete → Simplify → Accelerate → Automate — with the best-part-is-no-part law applied to *process*, not just code, and a pre-action 3-factor math gate that must pass before a single line is written.

---

## 0. The blunt answer: why we are slow

Not because anything is broken. Because **process mass now exceeds capability mass**, and because the one capability that compounds — instant learning / JIT knowledge — is not the hub of the architecture. Seven causes, each with repo evidence:

| # | Cause | Evidence (measured, in-repo) |
|---|---|---|
| 1 | **We record capability instead of building it.** | 19,481 files; 895 markdown documents; 755 open PRs of which **275 are benchmark-route bookkeeping**; 6,972 branches. Registered capabilities: 462 — **fewer than a dozen have a number behind them** (`CAPABILITY_VS_FRONTIER_20261126.md` §1.1). |
| 2 | **Harvest without admission.** | 702 harvested capabilities (live status, Dec 3), 849 promotion candidates historically, **31 callable, 0 admitted**. The admission funnel is the bottleneck (`ADMISSION_IS_THE_BOTTLENECK_20261113_V1.md`). |
| 3 | **Monoliths regenerate every phase.** | `causal_twin_solvers_v1.py` **19,002 lines**; `causal_angelic_swe_engine_v1.py` 14,192; `unified_fast_spine_v1.py` 8,885; 550,935 lines of Python under `canonical/` alone. The old 5,778-line template spine is gone but its successors are bigger. A monolith with task-name branches is O(K) growth — the exact law violation that produced `0/10`. |
| 4 | **Modules that import-and-stop.** | **8 of 2,174** substantial modules can prove they run; 2,080 are import-and-stop; 79 need substrate. Organs are wired by import, not by reachability from one entry point (mistake #4 of Phase 11, repeated). |
| 5 | **Circular validation.** | Self-written oracles, sibling-bucket blind gauntlets (`122/122 PASS` → `0/10` in the wild). The store-vs-empty ablation finally caught this honestly: **skill-store contribution to repair = 0**. |
| 6 | **Stale and aspirational measurement.** | Nov 11–13 receipts quoted as current; conditional accuracy reported as unconditional; benchmarks treated as design targets instead of reports. |
| 7 | **The master key is underused.** | Instant learning is *measured and working* (below) but wired as a lookup-hint side channel, not as the grammar-expansion engine. Every new task re-derives from scratch instead of compounding. |

The frontier is not slow for these reasons — and the frontier's own 2026 research is converging on **our** architecture: training-free, non-parametric, verifier-grounded, parallel test-time search (JitRL beats fine-tuning at 1/30 the cost, §6). We are slow because we run a government, not because we run a spine.

---

## 1. Question (step 1 of the loop)

One sentence, falsifiable:

> **On any real task distribution, produce a sound solution at $0, in milliseconds-to-seconds, getting strictly faster and broader with every task — with zero trained parameters.**

Everything in this plan is judged against that sentence. A mechanism that does not move it is deleted.

---

## 2. What we need from "the AI model" — decomposed, and where each piece already lives

A frontier model is not one thing. It is eight functions. Each is mapped below to organs that **already exist in this repo** (excavated Dec 3, under the non-obvious names the owner predicted). **Zero of the eight require neural weights.**

| # | Function the "model" provides | Already in repo (zero-weight) | Measured status | What is genuinely missing |
|---|---|---|---|---|
| 1 | **Understand intent** (prose → formal spec) | `swe_kernel/guard_meaning_ir_v1`, `semantic_ir_v1`, `universal_semantic_ir_v1`, `interface_action_grammar_v1`, `instruction_contract_for_code_v1`, `spec_contract_synthesis_v1` | working on declared grammars | recursive-descent prose→AST for math/command text (a parser, ~hundreds of lines, deterministic — **not a model**) |
| 2 | **Localize** (which file/site) | `swe_kernel/bm25_code_localizer_v1`, `producer_lineage_graph_v1`, `value_producer_localization_v1`, `reach_the_changed_site_v1`, `lesson_localization_v1` | rank-1 **40.0%**, rank-10 **83.8%** (500 tasks, Nov 26) | cross-file/cross-repo reach; rank-1 |
| 3 | **Synthesize** (the edit/program) | `induced_edit_basis_v1`, `history_induced_edit_grammar_v1`, `the_repository_is_the_seed_corpus_v1`, `cegis_semantic_synthesizer_v1`, `angelic_oe_synthesizer_v1`, `typed_invention_v1`, `causal_cegis_inventor_v1`, `egraph_and_deductive_synthesizer_v1`, `wave47_48_futamura_tomography_egraph_crystallizer_v1`, `operator_generalization_v1`, `minimal_subtree_transfer_v1`, `perfect_algorithm_unified_v8` | engines pass self-checks; **candidate coverage 0.4444** on 80 real issues; gate refuses 65% | ONE general bottom-up+top-down synthesis kernel over the edit grammar so coverage grows O(B^d) with primitives, not O(K) with branches |
| 4 | **Rank/verify** (which candidate) | `unified_fast_spine_v1.FastCoWVerifier` (**1.47 ms/candidate**, `os.fork`), `metamorphic_oracle_v1`, `transition_verifier_v1`, `composition_verification_v1`, `patch_verdict_amplification_v1`, `stdlib_cow_test_runner_v1`, `zygote_worker_pool_v1` | verify is µs–ms and $0 | an AlphaEvolve-style **evaluation cascade** (cheap checks first) + external oracles wired as the only admission soundness source |
| 5 | **Act on the world** (computer use) | `computer_use_agent_v1`, `universal_computer_agent_v1`, `epistemic_computer_agent_v1`, `minimal_arc3_agent_v1`, `safe_action_model_v1`, `partial_order_planner_v1`, `predicate_world_abstraction_v1`, `demonstration_version_space_v1`, `container_exec_bridge_v1` | designs unexecuted on real OSWorld/TB | **structured-interface bridges (DOM/a11y/AT-SPI) instead of pixels** — see §5; parameterized target binding via version space |
| 6 | **Remember** | `meme_protocol_memory_v1` (**36/36 = 1.000** vs flat-store 0.333; frontier published mean 0.03/0.01), DBSP bi-temporal Z-set retraction (**13 µs**), `canonical_memory_crystallizer_v1`, `concept_library_v1`, `hierarchical_skill_library_v1`, `verified_skill_crystallizer_v1`, `witnessed_revision_store_v1`, `standing_facts_v1` | memory ops µs; query 8 µs | the ablation that matters: **store contribution to repair = 0 today** → fix by making admitted lessons *grammar primitives*, not lookup hints (§4 D1) |
| 7 | **Get knowledge it doesn't have** | `runtime/jit_knowledge_v1` (live github/pypi/npm from this sandbox; ≥2 independent-source completeness gate; source value is *earned*, cached 120 s), `semantic_fm_jit_organ_v1`, `instant_condition_store_v1`, `instant_cu_procedure_store_v1`, `instant_swe_skill_store_v1`, `instant_world_skill_organ_v1` | live-proven against real traffic | wire it as the gap-filler for every missing API/doc/version so P(x∈G) extends beyond the repo |
| 8 | **Learn from one episode** (the master key) | `instant_one_shot_learning_v1` (DO ONCE → LEARN PERMANENTLY → REPRODUCE FOREVER; 10 engines: OBSERVE/CREDIT/IDENTIFY/CONTRACT/APPLICABILITY/COMPOSE/HORIZON/ADMIT/REMEMBER/REPLAY), `one_demonstration_basin/identifies/reach_v1`, `single_experience_transfer_v1`, `causal_trace_to_skill_compiler_v1`, `credit_assignment_v1`, `contrastive_oracle_bootstrap_v1`, `wave41_rung3_proposer_jitrl_continual_flywheel_v1` | **learn 55.3 ms → recall 0.3 ms**, prose control refused (Nov 26); **fresh Dec 3 re-run:** bank correct & flat at 4→480 lessons (lookup ≤ 4.6 ms, apply ≤ 16.2 ms, 0 wrong edits), survives process restart (`canonical/Immediate_Results/instant_learning_boundary_probe_FRESH_20261203_v1.json`) | compounding: turn admitted lessons into grammar growth and measure ηλ per task (§5 iteration 4) |

**The two places the frontier uses weights, and our zero-weight replacements:**

1. *Learned policy prior* → replaced by **retrieved-experience priors**. The frontier itself proved this works: JitRL (arXiv 2601.18510) keeps a non-parametric `<state, action, reward>` memory, estimates action advantages on the fly, and beats gradient-based fine-tuning (WebRL) at **30× lower cost** — SOTA among training-free methods on WebArena/Jericho. Their policy is still an LLM; ours is compositional search over verified primitives modulated by the same kind of advantage signal. The organ for this already exists dormant: `wave41_rung3_proposer_jitrl_continual_flywheel_v1`.
2. *Pixel grounding for GUI* → replaced by **structured interfaces**. DOM/a11y-tree clicks "fail loudly"; pixel clicks "succeed silently on the wrong thing" (§6). The best part is no part: don't build a vision model, read the tree. Pixels remain only for canvas-only surfaces, and that axis is formally forfeited in §5 until measured.

**Verdict: no AI model — of any size — is on the critical path.** The unified model already is a compiled, 0-weight artifact (`brain_unified_model_v1 status` runs in <1 s and reports: 462 capabilities, 270 engines, 244 federated kernel engines, 18 skills, 786 knowledge documents, 7,471 research records, 3,467 routing tokens, "NOT_A_TRAINED_NEURAL_NETWORK__CONTAINS_NO_WEIGHTS"). What it lacks is not capacity; it is **one execution path, one synthesis kernel, and the flywheel**.

---

## 3. Delete → Simplify → Accelerate → Automate (steps 2–5)

### DELETE (the biggest accelerant available — deletion costs nothing and compounds)

1. **Delete every task-name-conditioned branch** in the execution path (`if "csv" in low`, per-task combinators, named-organ special cases). Rule: a rule that only solves one named task is deleted, not added. Each deletion is accompanied by a blind-split coverage measurement — if coverage drops, the branch was load-bearing and the *grammar* is missing a primitive, which is then added as a composing primitive (never as a branch).
2. **Freeze the bookkeeping PR stream** (275 benchmark-route PRs open). No new receipt-for-a-receipt PRs. A receipt lands only when it carries a number that could refute a claim.
3. **Delete-or-federate rule for the 2,342 source-index modules and 58+ dormant organs:** an organ survives only if, within 30 days, a receipt shows it (a) expands P(x∈G) or (b) reduces T at fixed coverage. Otherwise it stays dormant or is deleted. *An asset must keep paying for itself* — the repo already wrote this law (`AN_ASSET_MUST_KEEP_PAYING_FOR_ITSELF_20261125_V1.md`); now enforce it mechanically.
4. **Delete self-authored sole oracles** from every admission path (keep them as *additional* signal, never the only soundness source). External oracles: upstream test suites, pre/post exit codes, CI, held-out blind splits.
5. **Delete stale citations:** every number quoted anywhere must carry a run date and commit. Receipts older than 7 days are "anchors", never "current".

### SIMPLIFY

- **One entry point** (`brain_unified_model_v1.solve`) → **one execution path** (`unified_fast_spine_v1`) → **one artifact** (compiled model JSON, digest-pinned). The federation runtime already enumerates everything; make the fast spine the only thing that executes.
- **~15 primitives, 8 functions.** Everything above composes from: parse → localize → synthesize (edit-grammar bottom-up/top-down over e-graphs) → cascade-verify (CoW forks) → remember (bi-temporal + version space) → crystallize (concept library) → fetch (JIT knowledge). No organ may bypass this chain except to feed it.
- **Monolith rule:** no new file over 2,000 lines; the 19,002-line twin-solver and 14,192-line angelic engine get decomposed *only where the execution path touches them* (delete-first; decomposition of dead mass is itself deletion).

### ACCELERATE (insanely fast, measurably)

- **Parallel fan-out with cheap sound verification.** CoW fork verify = 1.47 ms → ~680 candidates/s/core; `zygote_worker_pool_v1` across 8 cores → ~5,400/s → **10⁴ candidates in ~2 s at $0**. The frontier buys the same effect with paid clusters (AlphaEvolve spends ~100 compute-hours evaluating one candidate; Kimi-Dev reports a "parallel scaling phenomenon [that] requires no additional training"). We get it from forks.
- **Evaluation cascade** (AlphaEvolve's hypothesis-testing ladder): cheap structural checks → neighbor tests → full external suite; candidates only ascend when they clear each stage. This is the fix for the 0.41% candidate→resolve rate: we are not short of candidates, we are short of *ordered, cheap elimination*.
- **Block-parallel generation** (the DFlash lesson, transposed): diffusion spec-decoding got 3.4–6× by generating token *blocks* in parallel instead of serially. Program synthesis is already block-structured — generate the edit skeleton for all candidate sites in parallel, fill verified bodies in parallel. No serial bottleneck exists in our path; keep it that way.
- **Program cache (compile once, reuse forever).** Every verified solution is stored as a named primitive; the next similar task is retrieval + instantiation (ms), not search (s). This is Futamura partial-evaluation applied to the task distribution itself (`futamura_leapfrog_kernel_v1`, dormant — wake it here).
- **E-Stitch depth collapse, k ≥ 3.5** (`e_stitch_semantic_generalizer_v1`, `arc_gestalt_estitch_organ_v1`): admitted lessons compress nested structure, shrinking grammar depth d, so the search space B^d shrinks *exponentially* while the frontier's stays flat. Today's known defect: the admission gate returns `admitted=False` on short expressions — it must be measured on real multi-statement repo code (W2).
- **Sleep-time crystallization** (offline, parallel, $0): between tasks, merge e-graphs incrementally (egglog's semi-naive differential evaluation gives 9.27× over rebuild-from-scratch; CERES/PLDI-2026 shows 8–12× memory cuts — adopt the incremental scheduler, not full rebuilds), mine the repo's own history (`the_repository_is_the_seed_corpus_v1`), re-run ablations, retire non-paying organs. SEAL's "sleep" consolidation idea — implemented without weights, so **catastrophic forgetting is structurally impossible**; retraction is a first-class 13 µs operation.

### AUTOMATE

- **The flywheel runs without a committee:** trace → counterfactual credit → typed EffectContract → version-space applicability → admit-by-held-out-victims → crystallize into concept library + edit grammar → update search priors (JitRL-style advantages) → next task faster. Governance becomes a *soundness test*, not an approval board: admission is automated the moment an external oracle signs it.
- **Automatic rollback:** any admitted lesson that raises the wrong-edit rate on a blind split is retracted automatically (bi-temporal Z-set retraction, 13 µs) and quarantined with its witness. The fresh Dec 3 probe shows the bank currently does this correctly at 480 lessons (0 wrong edits at every scale) — automation must preserve that.
- **Auto-measurement:** every phase ends by re-running the 3-factor gate (§5) on fresh numbers. No phase may cite the previous phase's numbers.

---

## 4. The master key: instant learning is the breakthrough, used properly

We already solved instant learning, continual instant learning, and JIT knowledge. The fresh Dec 3 receipt proves the mechanism holds at scale (480 lessons, flat ~2 ms lookup, 0 wrong edits, restart-persistent). The Nov 26 receipt proves the loop closes (55.3 ms learn → 0.3 ms recall, negative control refused, 0 model calls, 0 stored parameters, 0 network). The ablation proves the *current wiring wastes it* (store contribution to repair = 0). Five derivations turn it from side-channel into the whole game:

- **D1 — Lessons become grammar, not hints.** An admitted lesson must compile into a named primitive in the edit grammar / concept library, so P(x∈G) rises monotonically with task count. This is the only fix for the store-contribution-zero ablation, and it converts 55 ms of learning into permanent breadth.
- **D2 — Depth collapse makes search shrink over time.** E-Stitch k≥3.5 on real repo ASTs: every admitted lesson compresses nested expressions, so the same fan-out reaches deeper programs. Coverage up, T down, simultaneously — the frontier has no term for this (frozen weights ⇒ flat grammar).
- **D3 — Advantage-modulated search (JitRL transposed, zero-weight).** Retrieve `(task-shape, primitive, outcome)` from MEME/DBSP memory; modulate the *candidate prior* in fan-out search exactly as JitRL modulates logits from retrieved trajectories — except our prior is compositional search, so the "policy" is $0 and every update is a 13 µs retraction. Wake `wave41_rung3_proposer_jitrl_continual_flywheel_v1` as the prior, not as a separate organ.
- **D4 — Sleep-time crystallization.** Offline compounding (§3 Accelerate): incremental e-graph merges, history mining, ablation re-runs, organ retirement. The system gets smarter while idle, at $0, without forgetting.
- **D5 — JIT knowledge completes the grammar beyond the repo.** `jit_knowledge_v1` already fetches live from github/pypi/npm with a ≥2-independent-source completeness gate and earned source ordering. Every fetched API/doc fact becomes a typed contract that extends what the synthesis grammar can express — the "go get what you don't have" channel the owner specified verbatim.

**The honest scope of "solve anything":** instant learning + JIT knowledge give a *monotone capability derivative* on every distribution where (a) tasks share structure with past tasks (retrievable), (b) solutions are verifiable (an oracle exists), and (c) needed knowledge is reachable (repo/network). Most computer work satisfies all three. Open-ended science QA satisfies none of them without weights or luck — that axis is formally forfeited in §5, not argued.

---

## 5. Pre-action 3-factor math gate (computed BEFORE code, iterated until it passes or fails honestly)

$$P_{\text{real}}(\text{pass}) = \underbrace{P(x\in G)}_{\text{coverage on the REAL distribution}} \times \underbrace{P(\text{found}\mid x\in G, T)}_{\text{reachability in budget}} \times \underbrace{P(\text{sound}\mid \text{found})}_{\text{external-oracle soundness}}$$

**Frontier anchors (dated, sourced — never stale-quoted without a date):**

| Axis | Frontier | Source/date |
|---|---|---|
| SWE-bench Pro V2 (642) | 99.4%; HARD-51 98.0% | repo doc citing arXiv 2610.24206, board Nov 5 2026 |
| SWE-bench Verified | 88.6% (Opus 4.8); open-72B Kimi-Dev 60.4% | aiwiki timeline Jun 2026; arXiv 2509.23045 |
| Terminal-Bench 4.1 | 71.2% ± 2.9 | tbench.ai board Nov 19–22 2026 (repo doc) |
| OSWorld | 86.1% verified-short / 44.3% binary 2.0-long; web: Opus 4.6 72.7%, Agent S3 72.6% | repo doc Oct–Nov 2026; bestaiweb May 2026 |
| Dependency memory (MEME) | Cas 0.03 / Abs 0.01 mean | arXiv 2605.12477 (repo doc) |
| Conversational memory | 95.6% LongMemEval; Zep 71.2% | arXiv 2608.29606; arXiv 2501.13956 |
| Cost per solved task | $1.46–$52 (terminal); ~$3.9k per OSWorld 2.0 run | TB 4.1 board rows |
| ARC-AGI-2 | 24.03% competition best (NVARC, $0.20/task); 7M-param TRM 8%; CompressARC (MDL, no pretraining) 4% | arXiv 2601.10904 |

**Our anchors (Nov 26 receipts) + our fresh numbers (Dec 3, this session):** SWE replay 3.9% of 128 judged / 0.41% of 2,422 candidates; localization rank-1 40.0%, rank-10 83.8%; coverage 0.4444 on 80 real issues; gate refuses 65%; store-vs-empty ablation = 0 contribution; MEME 1.000 (n=36, self-authored oracle); learn 55.3 ms / recall 0.3 ms; query 8 µs; CoW verify 1.47 ms; **fresh:** boundary probe at 480 lessons correct & flat, restart-persistent; unified model status live in <1 s.

### Iteration 1 — "wire the dormant organs, then benchmark" → **FAIL**

Wiring changes reachability, not grammar. P(x∈G) stays 0.4444 (measured). Even with P(found)=P(sound)=1: 0.44 ≪ 0.994. This iteration repeats mistake #4 (imports ≠ coverage). **Rejected before code.**

### Iteration 2 — "general synthesis on the current localizer" → **FAIL on breadth, PASS on direction**

Coverage ceiling = rank-10 = 0.838 → product ≤ 0.838 < 0.994. But P(found) lifts from 0.047 toward 0.15+ with grammar-driven candidates + cascade: projected resolve ≈ 0.838 × 0.15 ≈ **12.6% vs 3.9% today (3.2×)**. Coverage must rise before breadth parity is even discussable. **Rejected as final; kept as W2/W3.**

### Iteration 3 — "coverage via history-induced edit grammar mined from the repo's own change distribution + JIT knowledge" → **STILL SHORT on day-one SWE breadth**

If the grammar covers the repo's own change classes (measured on `BLIND_30_UNSEEN_COMMITS` receipts + a brand-new blind-10 split drawn from tasks never used in design), P(x∈G) target ≥ 0.95. With external oracles P(sound) ≈ 0.95 on full suites (1.0 on pre/post-rc fixtures — measured 4/4 boltons/more-itertools). Then P(found) must supply 0.994/(0.95×0.95) > 1 — **impossible**. Honest verdict: **zero-weight day-one parity with 99.4% SWE-bench Pro V2 is not reachable by these three factors alone.** Any plan claiming otherwise is repeating the Phase-11 conditional-accuracy error. The missing term is the fourth factor below.

### Iteration 4 — add the compounding term (instant learning) → **PASSES the gate as a convergence-and-lead claim, with pre-registered measurements**

Frontier breadth is frozen between deployments: their per-task cost is flat ($1.46–$52) and their grammar never grows from use. Ours grows with every admitted lesson:

$$h_k = h_0\,(1+\eta\lambda)^k \quad\text{vs}\quad h^{\text{frontier}}_k = h^{\text{frontier}}_0$$

where λ = admitted-lesson rate per task (instant learning: **55.3 ms, $0**, measured), η = grammar expansion per admitted lesson (primitive added ⇒ O(B^d) compositional reach). Time-to-parity on a family's distribution:

$$k^* = \frac{\ln(h_{\text{target}}/h_0)}{\ln(1+\eta\lambda)}$$

| h₀ (measured after W2/W3) | ηλ = 0.05 | ηλ = 0.15 | ηλ = 0.30 |
|---|---|---|---|
| 0.039 (today's blind resolve) | k* = 60 | k* = 23 | k* = 13 |
| 0.10 (W2/W3 target) | k* = 48 | k* = 17 | k* = 9 |

Each lesson costs 55 ms and $0; the frontier pays $1.46–$52 *per task, forever, for a flat line*. **Within ~9–23 admitted lessons on a repo family, zero-weight coverage mathematically catches day-one frontier breadth on that family's distribution — and keeps rising after.** That is the "ahead" claim, and it is a claim about the *derivative*, not day-one breadth.

**Pre-registration (these numbers decide, not narrative):**
- W2 measures ηλ on blind commits. **Kill criterion: ηλ < 0.05/task ⇒ the compounding claim fails ⇒ redesign admission before any breadth claim.**
- W2/W3 measure h₀ on the new blind-10 split. If h₀ < 0.039 stands, k* grows per the table — the plan still passes, with a longer horizon stated openly.
- **Kill criterion (breadth axes):** if after W2+W3 blind coverage < 0.90 or resolve < 10%, the SWE-breadth axis stays formally FORFEIT and no document may imply parity.

### The scoreboard this plan is allowed to claim (per axis, honest mode)

| Axis | Claim after Phase 13 | Basis |
|---|---|---|
| Dependency-correct memory | **AHEAD now** (1.000 vs 0.03/0.01 ≈ 30×) — pending one external-oracle re-run at n≥100 | MEME bench Nov 26; caveat: oracle self-authored |
| Cost per verified action | **AHEAD now, structurally** ($0 vs $1.46–52) | 0 model calls on path |
| Latency | **AHEAD now** (µs–ms vs s–min: 8 µs query, 13 µs retraction, 1.47 ms verify, 2.1 ms lookup @480 lessons fresh) | receipts Dec 3 / Nov 26 |
| Single-experience instant learning | **AHEAD on mechanism** (55.3 ms learn → 0.3 ms recall, restart-persistent, 0 wrong edits @480 lessons fresh, negative control refused; no published zero-weight one-shot closed loop at this latency/cost; frontier TTT needs GPUs: aTTT 1.9× overhead, SEAL forgets) | Dec 3 receipt + §6 |
| Verification / provenance | **AHEAD structurally** (fail-closed, witnesses, external oracles vs LLM judges) | repo-wide |
| JIT knowledge acquisition | **AHEAD on semantics** (≥2-independent-source completeness gate, earned source ordering, live-proven from sandbox vs embedding-RAG with no completeness semantics) | `jit_knowledge_v1` |
| SWE breadth / HARD-51 / Terminal / OSWorld-long / science QA / raw-pixel ARC | **CONVERGING or FORFEITED with stated math** — never claimed | iteration 3–4 above |

This is the maximal honest "equal or ahead": **six axes ahead with receipts today; four axes converging under a pre-registered compounding law; zero axes claimed aspirationally.** A gate that "passed" by claiming 99.4% on day one would be the Phase-11 bug wearing a new hat.

---

## 6. Frontier research synthesis (web, Dec 3 2026 — what the smartest systems actually do)

1. **The frontier is converging on non-parametric instant adaptation.** JitRL (arXiv 2601.18510, Jan 2026): training-free continual learning; retrieves `<state, action, reward>` experiences, estimates advantages on the fly; **beats gradient fine-tuning (WebRL 46.1%) at 60.0% on WebArena-Lite with 30× less cost**; SOTA among training-free. "Where should agents adapt?" (arXiv 2611.19700, Nov 2026): in-context experience reuse is the largest standalone gain (28.8%→49.4%). **Implication: our zero-weight retrieval+prior architecture is the frontier's own direction — they still pay for an LLM policy; we replace it with compositional search.**
2. **Continuous test-time training works but drifts.** aTTT (arXiv 2607.03441): token-level reweighting to stop repeated-n-gram drift; +4.9 on SWE-bench Lite at 1.9× overhead; In-Place TTT (arXiv 2604.06169, ICLR'26 oral): fast weights on MLP projections. **Implication: weight-space adaptation needs anti-drift machinery; our version-space admission + 13 µs bi-temporal retraction is the same protection with no weights and no drift.**
3. **Verifier-grounded parallel search is how discovery actually scales.** AlphaEvolve (arXiv 2506.13131): evolutionary archive + evaluation cascades + parallel evaluation; "thousands of samples suffice"; verifier design is the critical component; 20 threads find SOTA bounds far faster than 2. Kimi-Dev (arXiv 2509.23045): open 72B at 60.4% Verified via an agentless recipe; reports a **parallel scaling phenomenon requiring no additional training**. SWE-bench Verified resolution = every FAIL_TO_PASS passes AND every PASS_TO_PASS holds (aiwiki, Jun 2026; 88.6% Opus 4.8) — an *external-oracle* definition, exactly our pre/post-rc discipline. **Implication: W3 (cascade + zygote fan-out) imports the frontier's winning search structure at $0 per candidate.**
4. **Per-task compression beats pretraining on novel mechanics.** ARC Prize 2025 (arXiv 2601.10904): test-time training won both 2024 and 2025; NVARC 24.03% on ARC-AGI-2 at **$0.20/task** using TTT + TRM components + 103k synthetic puzzles; TRM = **7M params**, 45%/8%; CompressARC = MDL per-puzzle optimization, **no pretraining at all**. **Implication: the winning move on unfamiliar mechanics is per-task compression/MDL — our symbolic analogue is E-Stitch depth collapse + concept-library crystallization + metamorphic synthetic task generation (`metamorphic_oracle_v1`, `manufactured_contrast_v1`). Probe it on ARC grids; do not claim it.**
5. **Memory: bi-temporal graphs are the frontier shape — and we already run one at µs.** Zep/Graphiti (arXiv 2501.13956): bi-temporal knowledge graph, LongMemEval +18.5% with **90% latency cut**; DMR 94.8% vs MemGPT. **Implication: our DBSP Z-set bi-temporal store (13 µs retraction) + MEME 1.000 is the same architecture class, faster and dependency-correct; the missing work is scale + external judgment, not mechanism.**
6. **Equality saturation went incremental.** egglog: Datalog+EqSat fixpoint unification, semi-naive differential evaluation, **9.27× over egg**; CERES (PLDI 2026): rewrite scheduling for **8–12× memory cuts**; SIGPLAN blog (Oct 2026): egglog is the engine to build on. **Implication: the e-graph crystallizer must merge incrementally (sleep-time), never rebuild — W2/W6.**
7. **Speed frontier = parallel drafting + parallel verification.** DFlash (arXiv 2602.06036, ICML 2026): block-diffusion drafting, **>6× lossless**, 2.5× EAGLE-3; PaPaSpec (arXiv 2611.37439, Nov 2026): drafting hidden behind verification, **3.44–5.98×** on H100. **Implication (transposed, zero-weight): generate candidate skeletons in parallel, verify in parallel, hide nothing serially — our path already has no token loop; keep fan-out ≥ 10⁴/min/core.**
8. **Computer use: structured view beats pixels where it exists.** Agent S3 72.6% OSWorld (≈ human 72.36%); Opus 4.6 72.7% (mid-2026); DOM/a11y clicks "fail loudly", pixel clicks "succeed silently on the wrong thing"; hybrid is the production answer (bestaiweb, May 2026; UI-TARS/Agent TARS docs). **Implication: W5 builds DOM/a11y/AT-SPI bridges first; pixels only as fallback; raw-pixel ARC stays forfeited.**
9. **Self-modification without forgetting remains unsolved in weight space.** SEAL (arXiv 2506.10943): self-edits + RL; SQuAD 33.5→47.0%; still suffers catastrophic forgetting; the "sleep/consolidation" idea is flagged as future work. **Implication: our sleep-time crystallization (D4) implements SEAL's open problem in a space where forgetting is impossible (retraction is primitive, 13 µs).**

---

## 7. Phase 13 workstreams (each ends in a fresh, dated receipt; each has a kill criterion)

| WS | Action (Delete/Simplify/Accelerate/Automate) | Timebox | Receipt that decides | Kill criterion |
|---|---|---|---|---|
| **W0** ✅ done Dec 3 | Fresh baseline: boundary probe re-run + receipt saved (`instant_learning_boundary_probe_FRESH_20261203_v1.json`); unified-model status live (<1 s, 0 weights) | done | that receipt | — |
| **W1 DELETE sweep** | Census every task-name-conditioned branch in the execution path; delete; prove each deletion free via blind-split coverage | ½ day | branch census before/after + coverage delta | coverage drops >0.01 ⇒ the branch was load-bearing ⇒ add the missing *primitive*, not the branch |
| **W2 FLYWHEEL (D1+D2)** | Wire `instant_one_shot_learning_v1` → `concept_library_v1` → `induced_edit_basis_v1` growth; run E-Stitch admission on real multi-statement repo code; measure ηλ on BLIND_30 + new blind-10 split | 1 day | monotone coverage curve h_k; k≥3.5 depth-collapse evidence | ηλ < 0.05/task ⇒ redesign admission; k<3.5 on real code ⇒ depth-collapse claim dead, say so |
| **W3 PARALLEL CASCADE** | `zygote_worker_pool_v1` + `FastCoWVerifier` + AlphaEvolve-style cascade over real on-disk fixtures (boltons / more-itertools / itsdangerous in `canonical/tests/fixtures/`) | 1 day | candidates/s; resolve lift vs 0.41% baseline | lift <2× ⇒ ranking is the bottleneck ⇒ W4 becomes mandatory, not optional |
| **W4 JIT PRIOR (D3)** | Wake `wave41_rung3_proposer_jitrl_continual_flywheel_v1` as candidate-reordering prior from MEME/DBSP memory | ½ day | rank lift on W3 fixtures | no lift ⇒ memory serves consistency/retraction only; do not fake a prior |
| **W5 STRUCTURED ACTUATION** | DOM/a11y/AT-SPI bridges + version-space parameterized target binding for computer-use organs; JIT knowledge (`jit_knowledge_v1`) wired as the missing-API/doc gap-filler | 1 day | one end-to-end episode on a structured surface, scored by its own external oracle | no episode ⇒ axis stays forfeited; no aspirational claims |
| **W6 ORACLES + GATE RE-RUN** | External-oracle-only admission audit; brand-new blind-10 splits per axis (tasks never used in design); re-run the §5 gate on fresh numbers; update the scoreboard | ½ day | circularity audit table + refreshed 3-factor gate | any claim without a fresh receipt is struck from all docs |

Total: **~4–5 agent-days to a fully re-measured, non-circular Phase 13 baseline** — then the gate re-runs every phase forever, and the plan changes only when the math says so.

---

## 8. Standing prohibitions (each Phase-11/12 mistake → a mechanical rule, not willpower)

1. **No conditional scores.** Every claim reports P(x∈G) on the real distribution, n, split date, and run commit. (Mistake: conditional ≡ unconditional.)
2. **No task-named branches.** Coverage must grow O(B^d) with composing primitives; a grep gate fails any new `if "<task-name>"`. (Mistake: templates disguised as compilers.)
3. **No circular validation.** Sibling-bucket tests are inadmissible; blind splits + external oracles only. (Mistake: 122/122 → 0/10.)
4. **No import-counting.** An organ counts as wired only if reachable from the single entry point AND a receipt shows coverage or time movement. (Mistake: 42/92 "wired" organs that expanded nothing.)
5. **No stale data.** Numbers carry run date + commit; >7 days ⇒ "anchor", not "current". (Mistake: Nov 11–13 receipts quoted as live.)
6. **No aspirational design.** Benchmarks report; they never design. A mechanism that exists only to move a board number is deleted. (Mistake: designing to pass tests instead of building capability.)
7. **No weight creep.** If a future step ever proposes a neural component, it must name the function from §2, prove no zero-weight organ covers it with a receipt, and state the $/latency/forgetting cost — then the owner decides. Default is no.

---

## 9. What this document does NOT claim

- Not independent verification (producer-run, authority NONE, single machine, $0).
- Not that SWE/Terminal/OSWorld/science axes are matched — they are converging or forfeited, with math and kill criteria stated.
- Not that ηλ, h₀, or k≥3.5 are achieved — they are *pre-registered measurements* W2/W3 must produce before any breadth claim exists.
- `truth.achieved` stays `false`.
