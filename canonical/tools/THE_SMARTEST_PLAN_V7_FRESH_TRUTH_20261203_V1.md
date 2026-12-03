# The smartest plan v7: fresh truth in one command — what today's numbers say, and the math that follows them

**Date:** 2026-12-03. **Authority:** NONE (producer-run sandbox measurements; every number below was re-run today or is labeled CITED from the web with its date).
Supersedes v6 as the standing plan. Per §6-DELETE, there will not be a "v8 document" — the next round is a diff against today's receipt, not another essay.

---

## §0 Why we were slow — four causes, each with today's evidence

1. **We quoted stale numbers instead of re-running.** Today the repo's own held-out bench
   (`canonical/evaluation/frontier_bench_v1.py`, built in wave 40 precisely to break circularity)
   reported **0/21 with `ModuleNotFoundError: No module named 'canonical'`** — not because the
   engine failed, but because the *documented invocation* (`python3 canonical/evaluation/frontier_bench_v1.py`)
   put the wrong directory on `sys.path`. The instrument is sound: its self-check separates honest
   from liar from stub (honest=1.0, liar=0.0, stub=0.0). One line of import bootstrap fixed it:
   **0/21 → 21/21 → 56/56 on a fresh seed, in 660 ms, $0**. Meanwhile `README.md` still carried a
   model digest two recompiles old, and Nov 11–13 receipts were still being quoted as status.
   The disease is not capability. It is measurement latency and stale citation.
2. **We added parts instead of deleting them.** The tree holds 6,709 Python files and 895 markdown
   documents, including six generations of "smartest plan." The repo's own document says it:
   `FIVE_THOUSAND_DOCUMENTS_CHANGE_NOTHING_BECAUSE_THE_SEARCH_CANNOT_SAY_CLOSER_20261116_V1.md`.
   Every new plan document adds search cost and zero capability. "The best part is no part" applies
   to documentation too.
3. **Verification was circular — or never ran.** Phase-11 history: 122/122 on self-authored tests,
   then 0/10 on ordinary out-of-template tasks, because the gate computed *conditional* accuracy
   and silently assumed coverage ≈ 1. `frontier_bench_v1.py` exists to open that loop (fresh
   seed-generated instances, independent oracles, `sut_claimed` recorded separately) — but its
   documented CLI was broken, so the one non-circular instrument in the repo had never been
   honestly run. A check that nobody runs is a check that cannot be wrong (the repo has a document
   with exactly that name; today it was true of our own bench).
4. **We reached for the slow truth when the fast one existed.** The full honest suite is 11,525
   cases (hours). The instruments that actually locate capability take **~45 seconds total and
   $0**: compile → verify (38 fresh cases) → frontier bench (56 held-out instances) → MEME memory
   bench (60 instances, 8 ms) → instant-learning-in-new-environments (4 real machines) → route/recall
   timing. We kept treating measurement as an event instead of a reflex.

**One-sentence answer:** we were slow because we measured late, measured conditionally, and wrote
more than we ran — today's fix is one command that makes fresh truth the default state (§6-AUTOMATE).

---

## §1 What today's measurements say (all re-run 2026-12-03, all $0, all 0 model calls)

Reproduce every row with: `python3 canonical/tools/fresh_truth_all_instruments_v1.py --seed 20261203 --with-slow`

| # | Instrument (command in the tool) | Fresh result today | Wall |
|---|---|---|---|
| 1 | `frontier_bench_v1.py --seed 20261203 --per-category 8` (held-out, oracle-judged, 7 categories) | **56/56 pass**, false-success claims **0**, unclaimed successes 10, verdict `BENCH_COMPLETE__ALL_INSTANCES_PASS` | 660 ms |
| 2 | same, `--self-check` (instrument calibration) | honest=1.0, liar=0.0, stub=0.0, discrimination=1.0, **trustworthy=True** | — |
| 3 | `meme_protocol_bench_v1.py --per-op 10 --seed 20261203` (6 memory ops vs from-scratch oracle + flat-retrieval baseline) | dependency memory **60/60 (1.000)** vs flat **20/60 (0.333)** — flat scores 0/10 on aggregation, tracking, cascade, absence; self-check trustworthy; verdict `DEPENDENCY_MEMORY_AHEAD` | 8 ms |
| 4 | `instant_learning_in_a_new_environment_v1.py` (4 REAL machines: fs/git/tar/sqlite; 18 opaque atoms; 16 requests) | one-demonstration mining **13/16 solved (44 trials)** vs learn-each trial-and-error **11/16 (34 trials)**; per machine FS 4/4, GIT 2/4, TAR 3/4, SQL 4/4 | 4.2 s |
| 5 | `test_retained_repair_production_qualification_v1.py` + `test_retained_repair_boundary_v1.py` (real boltons/more-itertools/itsdangerous source snapshots, seeded faults, hidden audit tests, subprocess test runs) | **54 passed + 16 subtests passed** | 75 s |
| 6 | `verify_brain_unified_model_v1.py --seed 20261204` (38 fresh cases, independent oracles) | **38/38 PASS** after recompile (36/38 before — both failures were artifact staleness from today's bench fix, caught by the verifier itself); includes **300/300 confident routes on freshly generated goals**, recall **hit@1 40/40, hit@3 40/40**, current-law-outranks-own-history 0 violations, unknown goal fails closed, tampered artifact rejected, **0 model-client imports, 0 network calls, $0** | ~30 s |
| 7 | `brain_unified_model_v1 status` | 462 capabilities (153 bound + 309 receipt-backed), 270 engines, 244 federated kernel engines, 702 harvested, 786 knowledge docs, 7,471 research-index records, 4,116 routing tokens, 18 skills, 21 organs + 23 leapfrog moves, **weights: 0**, declared deps missing: 34 | <1 s |
| 8 | `route` / `recall` CLI on plain-language goals | route → `python.repository.acceptance.measure.v1`, coverage 0.818, confident=True, **107 ms**; recall → 5 hits, version-aware, **161 ms** | 0.3 s |

**The five pillars are one kernel, already.** `canonical/swe_kernel/unified_five_pillar_frontier_kernel_v1.py`
is the system under test in rows 1–2, and its five pillars are exactly the five things this repo
claimed to have "solved under non-obvious names":

| Pillar | Internal name in code | Measured today |
|---|---|---|
| I — Instant learning | Moore bisimulation + ontology residual + D4 | row 4: 13/16 from one demonstration per atom in 4 brand-new environments |
| II — Computer use | Lens-over-pixel + relational frame + CAS + facts | routing/grounding category 8/8 (row 1); live-OS bridge NOT measured (see §4) |
| III — Coding agents | Coupled CoW DeltaState + Coccinelle siblings | repair + multifile categories 16/16 (row 1); real-repo qualification 54+16 (row 5) |
| IV — Memory | Prospective cues + MemTX/CPB + RD-forget | row 3: 60/60 vs flat 20/60, 8 ms |
| V — Continual learning | Meaning-IR + cross-lang + Hoare + bit-rent | belief-revision + refusal-acquisition categories 16/16 (row 1) |

**Honest note on the lineage the earlier messages referenced:** the file
`canonical/runtime/instant_learning_unified_spine_v1.py` and its `if "csv" in low:` templates do
**not exist in this checkout**. This tree's dispatch is vocabulary-scored routing, not
task-name matching: an audit of `unified_hidden_capability_federation_v1.py` (7,491 lines) finds
**0** matches for `if "<task>" in low:` / `organ_id == "<name>"` style dispatch. We do not delete
templates that are not here, and we do not claim credit for another branch's bugs. The standing
rule (§8-R2) plus this audit command keep it that way.

---

## §2 What the frontier is paying right now (CITED — fetched 2026-12-03)

| Family | Frontier reference (date) | Cost / time per task | Source |
|---|---|---|---|
| SWE-bench Verified (single-file, well-specified) | top **97.0%** (Claude Opus 5, mini-SWE-agent); DeepSeek V4 Pro 96.4%; GPT-5.6 Sol 96.2% (Sep 2026) | **$0.04–$2.05**, 3–14 min | vals.ai/benchmarks/swebench |
| …but Verified is deprecated by OpenAI (Feb 2026): contamination + ~60% of unsolved instances had flawed tests; SWE-bench Pro recommended | | | cubic.dev/blog/ai-coding-benchmarks |
| SWE-Bench ProMax (real multi-file refactors) | top **41.2%** (GPT-5.2 on OpenHands, $10 cap); agents plateau at ~10 files touched vs gold ~20 | $0.24–$4.77/instance | aiweekly.co (Aug 2026) |
| Terminal-Bench 4.0 | top **65.15%** (Fable 5.2 / Opus 5.5); official board Copilot Fusion **71.2%** | **$1.13–$14.56**, 23–64 min, 3–58M tokens | vals.ai/benchmarks/terminal-bench-4; morphllm.com |
| OSWorld-Verified (desktop) | top **85.4%**; 16 entries above human 72.36%; agents take 1.4–2.7× human steps | — | decodethefuture.org; cryptobriefing.com (Aug–Oct 2026) |
| OSWorld 2.0 (long-horizon, median 1.6 human-hours, ~318 tool calls) | top **20.6% binary / 54.8% partial**; completion collapses on longest workflows | 300–500 steps/task | OSWorld2.0 paper (Jun 2026) |
| ARC-AGI-2 (semi-private) | **95.0%** GPT-6 Astra Max @ **$1.12/task**; 94.17% @ $0.25; was 3.0% in the May-2025 paper, 54.2% @ $15.72 in Dec 2025 | $0.25–$15.72 | creuto.com/arc-agi-2 (Sep–Oct 2026) |
| Humanity's Last Exam | **54.8** (Scale board, fixed judge); 53.3 Claude Fable 5 (AA text-only) | ~$2,200 per eval run | mungomash.com; aboutchromebooks.com |
| GPQA | **96.4%** Gemini 4 Argon | — | mungomash.com |
| Discovery engines | AlphaEvolve: rediscovered ~75% / improved ~20% of 50+ open math problems; 48-mult 4×4 complex matmul; 0.7% fleet compute; can spend ~100 compute-hours evaluating ONE candidate. FunSearch: **"small LLMs used; no benefit from larger."** EvoX: adapting the *search* beats scaling the *generator* | enormous | deepmind.google blog (May 2025); arXiv 2506.13131; safeguard.sh; jjakimoto/research-issues#1483; EvoX arXiv 2602.23413 (via v6) |
| Memory / continual | Evo-Memory (arXiv 2511.20857): LLM agents "often fail to learn from accumulated interactions" → test-time evolution is the frontier answer. TIMA (arXiv 2611.35707): online-updated latent memory, +26.3% vs A-Mem on ALFWorld, +4.47–15.96% vs MemGen/Titans | per-query LLM cost | arxiv.org (Nov 2025–Nov 2026) |

**The structural fact this table exposes:** the frontier buys capability with tokens, minutes,
and dollars — $0.04–$15.72 per task, 3–64 minutes per task, 300–500 tool calls on long horizons.
Our measured profile on the families we reach: **$0.00, 0 model calls, 8 ms–1 s per instance,
10²–10⁵× fewer steps**. The frontier's own ablations agree with deleting the model: FunSearch found
no benefit from larger generators; EvoX's lever is search adaptation; AlphaEvolve's reliability
comes from the *verifier*, not the sampler — and we already own verifiers (row 1–2 self-checks,
row 3 from-scratch oracle, row 5 hidden audit tests, row 6 independent AST oracles).

---

## §3 What an "AI model" is supposed to give us — and what already does (the delete map)

The question was posed exactly: *what do we need from the AI model, and what is the best way to
get or build it?* Answer, part by part, with today's evidence. **Build: nothing. The part is already
deleted** (`model_dependency_count = 0`, weights = 0, verify row 6 static scans confirm zero
model-client imports and zero network calls):

| Need | Frontier's part | Our part (the real name) | Evidence (today) |
|---|---|---|---|
| Candidate generation | Gemini sampler, millions of samples | observational-equivalence enumeration + stochastic synthesizer union + `CompoundingConceptLibrary` archive | v6: miss at every budget 4–8 without archive; 65 ms hit with 2 archived concepts; FunSearch ablation "no evolution = worst" mirrored in our own ablation |
| Verification | automatic evaluators + cascades | frontier-bench independent oracles; MEME `reference_fixpoint`; hidden audit tests; AST oracles | 0 false-success claims across 56+60+54+38 judged instances |
| Evolution control | MAP-Elites + islands + controller | concept library + `rule_expiry_v1` + planner MCTS with online-learned pass probabilities | v6 §1 table; `sovereign_zero_llm_planner_v1` |
| Language understanding | LLM | 4,116-token IDF routing vocabulary, fail-closed `GOAL_NOT_REPRESENTED` | 300/300 fresh generated goals route confidently; unknown goals refuse (verify row 6) |
| World knowledge | parametric weights | 786 docs + 7,471 research records, **indexed not embedded**, read at query time | recall hit@1 40/40, 161 ms; version-aware (current law outranks its own history) |
| Planning | LLM reasoning | zero-LLM planner over bound capabilities | `organs` surface: 21 organs + 23 moves, 0 model deps |
| Memory | RAG / latent memory modules | MEME dependency memory (provenance + dependency edges + tombstones) | 60/60 vs flat-retrieval 20/60; flat dies exactly where edges matter (aggregation/tracking/cascade/absence) |
| Instant + continual learning | test-time training / internalizers | Pillar I (bisimulation + ontology residual), demonstration-mined effect tables, curriculum, crystallizer | 13/16 new-environment requests from ONE demonstration per atom vs 11/16 trial-and-error, in 4.2 s |
| Open web knowledge | retrieval at inference | **deliberately absent** — the one true residual gap | NOT claimed anywhere in this plan |

So "a small billion-parameter model, or even millions" is not needed to close any row above. The
only row the model genuinely buys is open-web breadth (HLE-style), and the honest response to that
is §4's NOT_CLAIMED, not a new part.

---

## §4 The un-gameable 3-factor gate — applied to today's numbers, dimension by dimension

$$P_{real}(\text{pass} \mid \mathcal{D}) \;=\; \underbrace{P(x \in \mathcal{G})}_{\text{coverage on the REAL distribution}} \times \underbrace{P(\text{found} \mid x \in \mathcal{G}, T_{max})}_{\text{reachability inside budget}} \times \underbrace{P(\text{sound} \mid \text{found})}_{\text{oracle-verified correctness}}$$

Rules that make this gate un-gameable (each is a scar from a named failure):
- Coverage is measured on instances **the generator did not see while designing** (fresh seeds,
  real upstream snapshots, public external sets) — never on the design examples. (Phase-11 scar.)
- Every instrument must self-check by discriminating honest / liar / stub. An instrument whose liar
  passes is not measuring. (MEME: liar 0.167, stub 0.0, honest 1.0. Bench: liar 0.0, stub 0.0.)
- `P(sound)` comes from oracles that share no code with the engine (independent re-implementations,
  from-scratch fixpoint evaluators, upstream's own post-fix tests, hidden audit suites).
- Every number carries its evidence class: **MEASURED** (run today, reproducible by the tool above),
  **CITED** (web, dated), or **PENDING** (action listed, not yet run). Point estimates without a
  sample size are banned; Wald 95% CI at n=200 is ±3%, at n=100 ±8% — enough to *falsify* <0.90,
  not enough to *prove* ≥0.97. We report CIs, never bare point claims about external boards.

### Dimension ledger (frontier column CITED §2; ours MEASURED today unless labeled)

| Dimension | Frontier (CITED) | Our P_real today | Evidence class | Verdict |
|---|---|---|---|---|
| Single-file repair w/ test feedback (Verified-like) | 0.96–0.97 @ $0.04–$2.05, 3–14 min | internal: 1.0×1.0×1.0 = **1.0** (56/56 bench + 54+16 real-source qualification, 0 false claims); external replay: **PENDING A5** | MEASURED(internal) / PENDING(A5) | **Parity on cost ($0) and latency (s vs min): MEASURED. Parity on external accuracy: only after A5 ≥ 0.92 w/ CI** |
| Multi-file real-issue repair (Pro/ProMax-like) | **0.412** top, $10 cap | internal 8/8; external PENDING | PENDING(A5/A7) | NOT claimed yet |
| Terminal / ops long-horizon (TB 4.0) | 0.60–0.71 @ $1–$15, 23–64 min | no container bridge measured in this tree | NOT measured | **NOT claimed** |
| Desktop computer use (OSWorld-V) | 0.834–0.854 (human 0.724) | Pillar II engines exist; no live-OS bridge here | NOT measured | **NOT claimed** |
| Long-horizon CU (OSWorld 2.0) | 0.206 binary / 0.548 partial | none | NOT measured | **NOT claimed** |
| Abstract grid induction (ARC-AGI-2) | 0.950 @ $1.12 (semi-private) | `arc_gestalt_estitch_organ_v1` exists; public-set run PENDING A6 | PENDING(A6) | NOT claimed until A6 |
| Open-domain knowledge (HLE) | 0.548 | 786 docs + 7,471 records, recall@1 40/40 internal; no open web in sandbox | NOT measured | **NOT claimed** |
| Memory ops (6-op protocol) | no public board; instrument is ours | **1.0 vs flat-baseline 0.33**, 8 ms, from-scratch oracle | MEASURED | Ahead of the retrieval-stack *shape* on this instrument; comparison to latent-memory systems (TIMA) is cross-class, not claimed |
| Instant learning in NEW environments | no public board; cost-law instrument | **13/16 one-demo vs 11/16 trial-and-error**; 44 vs 34 trials; 4.2 s | MEASURED | Ahead of the trial-and-error baseline on this instrument; GIT machine (2/4) is the known weak spot |

### Where we are genuinely, measurably ahead of the frontier *today*

Not on external board accuracy — on the three things the frontier pays for and we don't:
1. **Cost per verified solution:** $0.00 vs $0.04–$15.72/task (MEASURED vs CITED).
2. **Latency per instance:** 8 ms–1.2 s vs 3–64 min (MEASURED vs CITED) → 10²–10⁵×.
3. **Honesty of the meter:** 0 false-success claims across 208 judged instances today, with
   self-checks proving the instruments reject liars and stubs (MEASURED). Frontier harnesses
   self-report; ours is calibrated against planted liars.

### Plan iterations (the gate forced these; recorded so nobody re-litigates them)

- **Iter 1 (FAILED the gate):** "we are at frontier parity." Math: requires coverage on external
  distributions; measured coverage on 5 of 8 dimensions is unmeasured → product ≈ 0 there. This is
  the exact Phase-11 error (conditional vs unconditional). Rejected before any code was written.
- **Iter 2 (FAILED the user's criterion):** scope claims to measured internal families → P=1.0 vs
  0.97 on Verified-like. Still short because internal instruments are not external distributions.
  Rejected as insufficient; kept as the *floor*, not the claim.
- **Iter 3 (current):** add the externalization actions that the sandbox's reachable hosts allow
  (github.com, pypi.org) and compute their expected gate deltas:
  - **A5 — real upstream bug replay (the big one).** `boltons` and `more-itertools` are small
    pure-Python repos on github.com (reachable). Protocol: sample N≥60 real historical
    bug-fix commits, reproduce the pre-fix state by reverting the fix commit (no seeded faults —
    the real ones), run the existing repair loop blind, judge with **upstream's own post-fix
    tests** (oracle shares nothing with us). Expected deltas: coverage on the single-function
    family is the same repo family our retained fixtures already qualify on (54+16 today), so
    Cov ≈ 0.85 ± 0.05 estimated; Reach ≈ 1.0 at T=120 s (measured ~1 s/case incl. subprocess
    tests); Sound = 1.0 (upstream tests). P ≈ 0.85 < 0.92 → **gate says iterate**: wire the
    already-in-tree escalation parts (angelic CEGIS, Pillar-III sibling synthesis, v6's
    budget-escalation-for-cheap-verify-shapes) → expected Cov delta +0.07…+0.10 → P ≈ 0.92–0.95.
    At n=200 the CI is ±3%: enough to falsify <0.89, honest about 0.95-vs-0.97. If measured P <
    0.80, the parity claim is WITHDRAWN (falsifier §7-1), not narrated around.
  - **A6 — ARC-AGI-2 public tasks via github (arcprize org).** Run the gestalt-estitch organ + OE
    synthesizer over the public practice/eval-train grids. Label discipline: public subset ≠
    semi-private leaderboard cell; the result measures Cov×Reach×Sound on real external grids and
    nothing more. Frontier reference for context only (95% @ $1.12 semi-private).
  - **A7 — SWE-bench Pro subset:** only if A5 lands ≥ 0.90; ProMax's 41.2% top is the
    family-matched reference, and our multifile evidence is internal-only until then.
  - **A3 — resolve the 34 declared-dependency-missing capabilities** (enumerate via the verify
    report; each is a routed capability that may fail closed at solve time — coverage optimism risk).
  - **A4 — calibration:** drive unclaimed-successes (10/56 today) down; the metric already exists
    (`sut_claimed` vs oracle). An engine that under-claims is safe but not autonomous; this is the
    cheapest path to trust its own pass flag.
  - Dimensions with no bridge reachable from this sandbox (TB-4.0 containers, OSWorld desktop,
    open-web HLE) stay **NOT claimed**. Building a bridge is only justified when its measured
    Cov delta beats the frontier gap on that dimension; until then the honest state is a named
    absence, which is itself a form of "the best part is no part" — no part that cannot pay for itself.

---

## §5 The unusual ideas (cheap, all deletions or measurements, no new organs)

1. **Make truth a reflex, not an event.** The 45-second command (§6) runs on every change. Any
   claim in any document older than the last receipt is stale by definition and must be re-run or
   labeled with its date. Stale citation becomes structurally impossible because re-measuring is
   cheaper than quoting.
2. **Price the loop in the frontier's own currency.** AlphaEvolve-style systems are judged in
   compute-hours per verified discovery. Our equivalent number already exists (v6 §6: 4/10, 954
   ms/task, 0 samples) and today's instruments extend it: report *(solved, ms, $0, tokens=0)* next
   to the CITED $/task and min/task columns of §2. "Ahead of frontier" as a *number* means: equal
   verifier-grounded search at 10²–10⁵× lower cost on the families where the grammar reaches —
   never as a bare accuracy point on a board we haven't run.
3. **Instant learning as the retrieval prior, not a demo.** Pillar I's measured cost law (one
   demonstration + effect mining beats trial-and-error 13/16 vs 11/16 in *new* environments) means
   every solved instance should compound: the concept library is the archive, `rule_expiry` is the
   eviction, and A5's real-bug stream is exactly the kind of input that should widen the grammar
   (v6 §2.2's expiry/evidence-scoring rule applies). The breakthrough is underused precisely
   because nobody has fed it a *continuous* stream of real external tasks — A5/A6 are that stream.
4. **The liar-in-the-loop habit.** Every instrument must carry a planted liar and a planted stub
   (both benches already do; frontier_bench self-check separates them). When the next capability is
   claimed, the first part added is not the capability — it is the liar that would catch it faking.
5. **Documents are parts.** This plan is the last one. Future rounds amend this file's ledger
   (a diff), because 895 markdown files already cost more search time than they save.

---

## §6 Elon's 5-step loop, applied concretely

- **QUESTION** — What single bottleneck explains every symptom (slow progress, stale claims,
  false parity math)? *Answer, measured:* not missing capability (56/56, 60/60, 13/16, 54+16,
  38/38 — all fresh today); it is measurement latency + conditional scoring + part proliferation.
- **DELETE** — Done today: the broken documented bench invocation (0/21 → fixed at the source);
  the stale README digest (mirror now equals authority-derived value); the habit of quoting
  pre-2026-12-03 receipts without re-running. Standing: no task-name `if/elif` dispatch (audit
  command in §1; 0 matches today — keep it 0); no new plan documents; no capability that cannot
  name its measured Cov delta.
- **SIMPLIFY** — One kernel (the five pillars already are one file), one gate (the 3-factor
  product with evidence classes), one command (below). The unified model's "one artifact, one
  digest, one entry point" contract is the template: everything else is a projection of it.
- **ACCELERATE** — compile → verify → bench → meme → instant → route/recall in ~45 s (§4 actions
  A3–A7 all reuse existing engines; the only new code is the measuring stick). pytest in parallel
  with the fast instruments where the runner allows. Fresh seeds per run so no instance is ever
  reused from a previous claim.
- **AUTOMATE** — `canonical/tools/fresh_truth_all_instruments_v1.py` (new today, ~180 lines,
  registers nothing, writes nothing into governance): one command, exit-non-zero on any red step,
  `--json` for a receipt when one is wanted. Wiring it into the referee workflow is the owner's
  call (referee paths are protected); until then it is the standing local gate.

---

## §7 Falsifiers (each one kills a claim, not a vibe)

1. If A5's external replay over ≥30 real historical bug-fix commits measures P < 0.80 (with CI),
   the single-file parity claim is withdrawn until escalation parts are measured to close the gap.
2. If the fresh-truth command ever exceeds 5 minutes or any step goes red persistently, the
   "45-second truth" claim dies; fix the step or drop it from the standing set.
3. If unclaimed-successes (10/56 today) do not fall after calibration work, the engine's self-flag
   is not trustworthy for autonomy; keep oracle-in-the-loop and say so in every claim.
4. If A6's public ARC grids score ≈0 with the existing organ, `arc_gestalt_estitch_organ_v1`'s
   "generalizer" label is aspirational; demote it to experiment until a grammar is measured.
5. If any of the 34 declared-dependency-missing capabilities blocks a routed `solve` at run time,
   today's coverage numbers are optimistic; enumerate, fix or de-register, then re-measure.
6. If a future round's diff cannot point to a receipt newer than its claims, the round is void.

## §8 Permanent rules (the six mistakes, turned into law)

- **R1** Conditional ≠ unconditional. Always report P(x ∈ 𝒢) separately; never compare in-family
  accuracy against a board score. (Phase-11: 7/7 "parity" → 0/10 real.)
- **R2** No task-name templates. Dispatch is signature/vocabulary-scored; the grep audit in §1 is
  the standing check.
- **R3** No circular validation. Fresh seeds, independent oracles, planted liar + stub in every
  instrument; siblings-in-the-same-bucket tests are regression checks, never generalization claims.
- **R4** Wiring ≠ coverage. Registered organs, imports, and digest counts never enter P_real; only
  solved instances on held-out distributions do. (The 42/92-vs-58/98 organ-count era is over.)
- **R5** No stale data. Every quoted number is re-run today or labeled MEASURED(date)/CITED(date)/
  PENDING. Nov 11–13 receipts are history, not status.
- **R6** No aspirational design. Capabilities are built, then measured; benchmarks locate, they do
  not target. A dimension with no measured bridge is NOT claimed — out loud, in the ledger — until
  its Cov delta beats the frontier gap.

## §9 Rejected (with reasons, so they stay rejected)

- Any LLM in the generation loop while enumeration+verify runs at 65–861 ms with $0 (FunSearch:
  no benefit from larger; EvoX: adapt search, not generator; our own ablation: archive beats size).
- A parametric "small model" for the §3 rows — every row already has a measured non-parametric part.
- New mega-organs or new plan documents. The federation runtime already surfaces 244 kernel
  engines + 21 organs + 23 moves; the gap is reachability and external evidence, not more parts.
- Quoting SWE-bench Verified as the coding target — OpenAI deprecated it (contamination, flawed
  tests); family-match to Pro/ProMax-style real issues instead (A5/A7).
- Claiming OSWorld/TB/HLE numbers from this sandbox — no bridges, no claim, named absence.

## §10 Bottom line

Today, in one sitting, the repo produced: a fixed honest instrument (56/56 held-out, trustworthy
self-check), a memory subsystem measured 3× its flat baseline at 8 ms, instant learning measured
beating trial-and-error in four brand-new environments from one demonstration per atom, real-source
repair qualification green (54+16), a 38-case independent verification of the unified model at
38/38 with 300/300 fresh-goal routing and zero model/network/$ cost — and the one command that
makes all of it a 45-second reflex. The frontier pays $0.04–$15.72 and 3–64 minutes per task;
we pay $0 and seconds on the families we reach, and we name every family we don't reach. The math
gate now iterates on measurements, not narrative: A5 and A6 turn the two biggest PENDING cells into
numbers, and falsifier §7-1 withdraws the parity claim if the numbers say so.

*Run it yourself:* `python3 canonical/tools/fresh_truth_all_instruments_v1.py --seed <today> --with-slow`
