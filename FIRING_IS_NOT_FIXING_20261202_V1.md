# Firing is not fixing — the instant-learning ceiling, measured test-graded, and the gate that cannot be fooled again

**Date:** 2026-12-02 · **Branch:** `arena/1f72bf0c-brain` @ `d925f5bc` · **Cost:** $0 · **Model calls:** 0 · **Stored parameters:** 0

---

## 0. The headline in one paragraph

The instant-learning claim was re-measured end to end on real commits with a new
test-graded probe. The shape layer improved since the 2026-11-26 receipt (cross-commit
applications fire **3/6**, up from 0/6 — the arity wall is gone from the current tree),
but **zero of the fired applications are correct**: 2 patched the target and changed
nothing under the target's own tests, 1 **regressed** the target (1 → 4 failing tests),
3 never fired. The measured wall is therefore not the admission gate, not the benchmark,
not the number of exposures, and not the arity precondition — it is that **a morphism
lifted from one fix encodes the surface form of that fix, not the invariant the next bug
violates**. Meanwhile the three-factor pre-action math gate is now executable
(`canonical/runtime/frontier_three_factor_gate_v1.py`): it reads only receipts that
exist on disk, and its verdicts today are **1 PARITY_AHEAD, 1 MECHANISM_LEAD,
3 STRUCTURAL_ADVANTAGE, 3 GAP, 7 FORFEIT**. The plan to reach SWE-resolution parity
with the current mechanism family is declared a **mathematical FAILURE** (best
projection ×4.0 short) and redesigned below; the plan to move instant-learning transfer
from 0 to ≥1 verified is **falsifiable and cheap**, and is the next action.

---

## 1. What was measured today (fresh, non-stale, on real commits)

Corpus: real `pallets/click` and `pallets/werkzeug` commits, cloned from github.com at
run time. Witnesses: `click@05f6fd0df` (help-record defaults), `click@c53d3732b`
(expression unwrap), `werkzeug@051fd6635` (trailing-whitespace guard). Targets:
`werkzeug@884437aef` ("fix boolean logic for external url", own tests:
`tests/test_routing.py`) and `click@fc518e412` ("Fix race condition on KeyboardInterrupt
in Command.main()", own tests: `tests/test_abort_interrupt.py`). Grading: each target's
**own** test files, checked out at the target commit onto a worktree of the target's
**parent** (the bug state); unpatched failures confirmed before any patch is applied
(F2P surface), then re-run with the skill's patch. The target's fixed source is never
read by the tool.

| Probe | Tool | Receipt |
|---|---|---|
| Shape: lifts, anti-unification, cross-commit firing | `canonical/tools/one_or_two_witness_generalization_probe_v1.py` (re-run; stale causal labels deleted) | `canonical/Immediate_Results/one_or_two_witness_generalization_probe_20261202_rerun_v1.json` |
| **Correctness: test-graded transfer** (new) | `canonical/tools/transfer_correctness_probe_v1.py` | `canonical/Immediate_Results/transfer_correctness_probe_20261202_v1.json` |
| Dependency memory re-run | `canonical/evaluation/meme_protocol_bench_v1.py` | reproduces `MEME_PROTOCOL_BENCH_V1_SCORECARD_20261126.json`: **36/36 = 1.000** vs flat control 0.333, discrimination 0.833, liar controls caught, 4.5 ms |

**Transfer correctness tally (6 pairs):** `TRANSFER_VERIFIED 0 · NO_EFFECT 2 ·
REGRESSION 1 · NOT_FIRED 3`.

The REGRESSION row is the most important single number in this document: applying a
learned skill to an unrelated bug **made a real project worse** under its own tests.
Firing must never be credited without the target's verifier judging.

---

## 2. Beliefs deleted today (Delete step, executed)

1. **"The composition operator refuses before inspecting (ARITY_MISMATCH_BEFORE)."**
   FALSE for the current tree. `anti_unify_subtree_morphisms` now searches variable-arity
   Semantic-IR cores. The probe's `refusal_reason` was a *guess computed from input
   arities*, not the operator's reason — a false causal claim baked into a tool's output.
   Deleted; the probe now reports `OPERATOR_RETURNED_NONE__CAUSE_NOT_REPORTED` and a
   separate informational `arity_differs` flag. Verdict renamed
   `ANTI_UNIFICATION_REFUSES_ON_ARY` → `NO_PAIRS_UNIFIED`.
2. **"Cross-commit firing shows instant learning transfers."** FALSE. 3/6 fire, 0/3 of
   the fired ones are correct, 1 regresses. The 2026-11-26 probe's own docstring said it:
   "a rewrite that applies is not a rewrite that is correct."
3. **"0/3 anti-unification is an arity bug to fix."** Superseded. With the arity wall
   gone, the three witness fixes still share no unifiable core — they are genuinely
   different rules (default injection vs expression unwrap vs empty-parameters guard).
   Forcing a common core would produce a degenerate rule the non-triviality check
   rejects anyway. The remaining question is not "why does anti-unification refuse" but
   **"what is the right unit of learning at all"** (§4, §7).
4. **Zero-spin disclosure about the conversation history this session inherited:** the
   file `canonical/runtime/instant_learning_unified_spine_v1.py` (quoted at "5,778 lines"
   with line numbers) **does not exist in this tree, in any branch, or anywhere in this
   repo's git history** (`git log --all --follow` and full-tree grep: zero hits). No
   document or code anywhere references "Phase 11/12/13" (zero hits). The real, on-disk
   lineage is the one cited by receipts: the 2026-11-24/26 ablation + generalization
   probes, the unified model (38/38 checks), and the organs named in §5. Anything
   quoted from the chat history that is not backed by a file on disk is treated as
   unlanded and is not repeated as fact here.

---

## 3. The three-factor gate, executable

`canonical/runtime/frontier_three_factor_gate_v1.py` implements

```
P_real(pass) = P(x ∈ G) × P(found | x ∈ G, T) × P(sound | found)
```

with six mechanical rules: every factor must point at a receipt file that exists; a
missing receipt deletes the claim (FORFEIT); "unknown" is never "competitive";
design-example provenance can never emit PARITY; GAP verdicts carry the shortfall as a
multiplier naming the factor to move; and `project()` computes a plan's predicted
product **before** code is written. Verdicts today:

| Axis | Product | Frontier | Verdict |
|---|---|---|---|
| dependency memory (MEME) | 1.000 | 0.03 (Cas) / 0.01 (Abs) | **PARITY_AHEAD** (n=36, honest small sample) |
| single-exposure learning loop | 1.000 (55.3 ms learn / 0.3 ms recall / $0) | no published equivalent | **MECHANISM_LEAD_UNRANKED** |
| cost per verified action | $0.00 | $1.46–$52.09/task | **STRUCTURAL_ADVANTAGE** |
| narrow-op latency | 8 µs–4.7 ms | seconds/step | **STRUCTURAL_ADVANTAGE** (scoped) |
| verification integrity | 38/38 fail-closed | LLM judges | **STRUCTURAL_ADVANTAGE** |
| SWE resolve (real replay) | 0.039 | 0.994 | **GAP ×25.4** (cov 0.558 · found 0.070 · sound 1.0) |
| fault localization (rank-1) | 0.400 | 0.927 | **GAP ×2.3** |
| instant-learning cross-bug transfer | 0.000 | bar: ≥1 verified | **GAP** (cov 0.5 · found 0.0 · sound 1.0) |
| HARD-51 · TB 4.1 · OSWorld · LongMemEval · GPQA · HLE · ARC-AGI-3 | — | — | **FORFEIT ×7** (never run; adapters exist, no scored episode) |

---

## 4. Pre-action math: every planned action, measured before it is taken

Computed with `project()` from the gate module — not asserted:

| Plan iteration | Factor moves | Predicted product | Gate says |
|---|---|---|---|
| **A. Precision fix** (the "cheap half" named by `WHERE_THE_SWE_BENCH_LOSS_IS`: 16/18 near-miss tasks blocked only by whole-module-run breakage visible in a local neighbor re-run that was never taken) | found 0.070 → 0.294 | 0.164 | PROJECTED_GAP **×6.1** — real, cheap, but not parity |
| **B. A + localization rank-10 reach as coverage** (0.558 → 0.838) | cov + found | 0.246 | PROJECTED_GAP **×4.0** — still not parity |
| **C. Validator-first skills** (see §7): unit of learning becomes (failure signature, executable validator, repair class); application gated by the validator and graded by the project's own tests; best case 1 of 3 fired applications verifies | found 0.0 → 0.333 | 0.167 > 0 | **PROJECTED_PARITY_AHEAD** against the bar of existence |
| **D. "Wire more engines / more exposures / more organs"** (the plan the history kept proposing) | none | **0.0** | **PROJECTED_GAP — declared FAILURE before writing code.** Governance already rejected this option by measurement on 2026-11-26; the math agrees. |

**The strategic conclusion the math forces.** On axes where the frontier score comes
from learned priors plus massive search (SWE resolution over 642 diverse repos, HLE,
GPQA, conversational memory), a zero-parameter symbolic engine cannot reach parity by
re-planning: the best honest projection is ×4.0 short, and closing that last factor
requires the priors themselves. Claiming otherwise is the exact Phase-11 error this
gate now makes impossible. Therefore:

- **Declared FAILURE:** "parity on all axes with the current mechanism family."
- **Redesign:** win the axes the mechanism family is *structurally* built to win —
  $0 cost, verification integrity, dependency memory, instant-learning *retention*
  (permanent, 55 ms, zero parameters — the fast-weight literature itself admits
  retention is its open problem), and validator-gated *transfer* — and convert every
  forfeit axis into one scored episode through the real harness. The frontier's own
  November 2026 evidence says the harness, not the model, is the lever there:
  openJiuwen's three harness mechanisms (probe-before-acting, verify-after-acting,
  bounded context) take OSWorld-Verified to **93.5%** with no training and no extra
  model calls in the loop (arXiv 2611.36988). This repo already owns the organs for
  all three (refusal-as-specification, fail-closed verified adapters, bounded routing);
  what it has never done is **run one scored episode end-to-end**.

---

## 5. What an "AI model" would have to provide — the seven functions, and what we own

The user's question "figure out exactly what we need from the model" decomposes into
seven functions. Five are owned in measured or organ form; one has a cheap symbolic
fix path; one is the only true model dependency — and even there the repo's answer is
fail-closed refusal plus just-in-time retrieval, not weights:

| # | Function a frontier agent provides | Repo owner (on disk) | Measured state |
|---|---|---|---|
| 1 | Open-vocabulary task understanding | routing vocabulary (1,729 tokens) + `GOAL_NOT_REPRESENTED` fail-closed | structural gap, by design: refusal names the missing word |
| 2 | Code localization | localization organs | rank-1 40%, rank-10 83.8% (500 tasks) — GAP ×2.3, fix path in §8 |
| 3 | Candidate repair generation | morphism lift + synthesis organs + instant SWE skill store | fires 3/6, verifies 0/6 — the wall this document measures |
| 4 | Action selection in environments | STRIPS+/A\*, version-space UI binder, Petri engines, `instant_world_skill_organ_v1` | organs exist; **zero scored episodes** — forfeit ×4 axes |
| 5 | Memory across sessions | MEME dependency store, instant stores (55 ms learn / 0.3 ms recall), `jit_knowledge_v1` (live retrieval from github/pypi/npm/docs/web with source credit and fail-closed resolution) | MEME **PARITY_AHEAD**; learn-once loop **MECHANISM_LEAD**; JIT knowledge indexed-not-embedded |
| 6 | Verification / soundness | fail-closed adapters, witnesses, referee re-runs, 38/38 model checks | **STRUCTURAL WIN** — the reason every other number here is checkable |
| 7 | World modeling for interactive tasks | `instant_world_skill_organ_v1`, ground-action memory | unmeasured; frontier analog is Tycho/OPINE-World (§6) |

The unified model (`canonical/runtime/brain_unified_model_v1.py`) already front-doors
1–6: `route` → `recall` → `solve`, with the skill store accepted as a solve input.
What is **not** automatic today: the write-back loop. A verified episode does not
persist itself into the instant store without the caller passing `skill_store`. The
5-step loop's Automate step (§7) closes exactly this.

---

## 6. Web research 2026-12-02: frontier mechanisms ↔ our organs under unfamiliar names

| Frontier mechanism (source) | What it actually is | Our organ under a non-obvious name | What to steal (small, no parts added) |
|---|---|---|---|
| uTTT / LaCT / FwPKM fast weights (arXiv 2610.05484, ICLR'26, 2601.00671) | context compressed into online-updated weights; papers themselves name long-run retention as the open problem | `instant_condition_store_v1`, `instant_swe_skill_store_v1` — symbolic, permanent, 55 ms, 0 parameters | nothing to steal; **our retention is structurally ahead of theirs** — say so with the receipts, not adjectives |
| Probe: JIT learning for bottom-up enumerative synthesis (Barké) | observational-equivalence pruning + just-in-time collection of partial solutions | e-graph/observational-equivalence organs + `concept_library_v1` anti-unification | make the *validator* the observational equivalence: a skill's holes are constrained by executable I/O behavior, not surface form |
| HSE: Hierarchical Skill Evolution (arXiv 2610.35616) | staged distillation task → repo → cross-repo; procedures ("bound your edits, validate changed behavior, re-localize"), not copied patches | `instant_swe_skill_store` admission gates + `abstain_gated_skill_induction_v1` | skills as **strategies with executable checks**, staged by repository — the validator-first design in §7 |
| MemGovern (arXiv 2601.06789) | 135k governed experience cards, symptom-index / resolution-layer split, +4.65% SWE-bench | MEME protocol memory + JIT knowledge index | split symptom (index layer) from repair logic (resolution layer) in skill records — both already exist as fields |
| Code-Isn't-Memory / ARISE (HF daily papers Oct 2026) | structural codebase index inside the harness; large localization gains, Pass@1 22% (+4.7) | localization organs (rank-1 40%) | a structural symbol/call index is the cheapest symbolic move on the ×2.3 localization GAP |
| Tycho / OPINE-World (arXiv 2607.28287, ARC-AGI-3) | executable world models built and **repaired against observations**; goal inference is separate from transition accuracy ("a simulator that reproduces dynamics may not have identified the objective") | `instant_world_skill_organ_v1` + STRIPS+/A\* | world model must carry a **goal hypothesis with its own test**, not just transitions; repair-on-mismatch loop already exists as `refute_skill` |
| openJiuwen hyper-agent harness (arXiv 2611.36988) | OSWorld-Verified 93.5% with 3 harness mechanisms, no training: probe-before-acting, verify-after-acting, bounded state | refusal-as-specification, fail-closed verified adapters, bounded routing vocabulary | **run one scored episode end-to-end** — the forfeit axes are harness problems we already have organs for |
| ADM: Active Dreaming Memory (engrxiv) + NeuroSynth (arXiv 2607.28663) | counterfactual-verified consolidation during "sleep"; dual plan/habit pathways; 95% retention @500 episodes | `refute_skill`, provisional→verified skill states, compression organs | consolidation = offline replay of admitted skills against their validators; the habit/provisional split already exists in the store's status field |
| Schrödinger's Code Repository (HF Oct 2026) | removing familiar repo cues degrades agents → published scores partly memorization | this repo's own non-circularity rules | confirms the gate's REAL_UNMODIFIED_TASKS provenance flag is the right instrument |

---

## 7. Elon's 5-step loop, applied strictly to the instant-learning gap

**1. QUESTION.** What must the system do that it provably cannot? Measured: a skill
from verified fix A must repair bug B under B's own tests. Today: 0/6, with 1
regression. The question is not "how do we generalize better" but "what is the unit of
learning that can be correct on an unseen bug at all?"

**2. DELETE.** Delete the morphism-as-transfer belief (measured above: surface-form
surgery does not transfer; 1 regression proves unguarded application is actively
harmful). Delete stale causal labels from tool output (done this session). Delete the
"wire more engines" plan (projected 0.0). Do **not** delete the store, the admission
gates, the lift, or anti-unification — they are load-bearing for the next design and
each has receipts.

**3. SIMPLIFY.** One primitive replaces the lift→anti-unify→apply chain as the unit of
learning: a **skill is `(failure_signature, executable_validator, repair_class)`**,
admitted only if the validator *re-fails on the source bug's pre-state* and *passes on
its post-state* (both already computable from provenance the store keeps), and applied
to a new bug only if the validator discriminates it (signature match + validator
re-run), with the project's own tests as the final referee. The validator is the
zero-parameter replacement for the frontier's learned priors: a prior is a compressed
prediction of what will break; a validator *is* that prediction, executable.

**4. ACCELERATE.** Nothing here needs speed work: learn is already 55.3 ms, recall
0.3 ms, the probe re-runs in seconds, grading one pair takes ~1.7 s of pytest.
Acceleration debt is elsewhere (never scored a single external episode); §8 item 3.

**5. AUTOMATE.** The three-factor gate is now code: `project()` computes any plan's
predicted product before execution; the transfer probe is re-runnable in one command;
the MEME bench re-runs in 5 ms. Wire the write-back: a verified solve episode persists
its lesson into the instant store automatically (store is already a solve input; the
missing half is the output side), and every receipt-producing tool writes its schema'd
JSON next to its predecessors.

---

## 8. Ordered next actions — each with its measurement and its falsification condition

1. **Validator-first skills (the §7 design), on the existing store.** No new organ;
   add the validator field + signature matcher + discriminate-before-apply to
   `instant_swe_skill_store_v1`. *Measure:* extend the transfer probe corpus to
   ~12 witnesses × ~12 targets from the real click/werkzeug history (recent bugfix
   commits with their own tests). *Falsification:* if the re-run still shows
   0 verified transfers, the morphism-lift family is declared dead and the unit of
   learning moves to HSE-style strategy skills (row 3 of §6) — stated here in advance
   so the next failure deletes a design, not the mission.
2. **Precision fix on the SWE replay path** (local neighbor-test re-run before any
   resolve claim — the receipt's own "cheap half"). *Measure:* re-run the 128-task
   replay; predicted resolved 5 → ≤21 (×6.1 shortfall remains — the document does not
   promise parity here, the gate forbids it). *Falsification:* if resolved does not
   move, the 16-task attribution in `WHERE_THE_SWE_BENCH_LOSS_IS` is wrong; re-decompose.
3. **One scored external episode, end to end** (any one OSWorld-Verified-style or
   Terminal-Bench task, harness published unedited). *Measure:* a receipt with a real
   number on a forfeit axis. *Falsification:* none needed — a number is a number;
   0% included. Until this exists, axes 3–5 and 15 stay FORFEIT and that is reported,
   not argued.
4. **Structural symbol index for localization** (Code-Isn't-Memory/ARISE row). *Measure:*
   rank-1 on the same 500 tasks; target ≥ 0.50 (moves the ×2.3 GAP toward ×1.9).
5. **Automated write-back** in the unified model's solve path (Automate step). *Measure:*
   ablation re-run where `general` arm is seeded *from the write-back of the same
   session's verified episodes*; pass = general strictly above cold under identical
   controls (the governance-mandated pass condition, unchanged).

---

## 9. Honest limits

- 6 pairs is a small corpus; "0 verified" bounds the current mechanism, it does not
  prove transfer impossible. The corpus extension in §8.1 is the measurement that does.
- Producer-run sandbox, authority NONE by design; no independent identity has re-run
  today's numbers. Click/werkzeug test environments needed two dependencies installed
  (`ephemeral_port_reserve`, `markupsafe`) — named here because a blocked referee hides
  capability failures behind environment failures.
- Frontier numbers in §3 are published board/vendor numbers on their stated dates, not
  like-for-like harness runs, exactly as `CAPABILITY_VS_FRONTIER_20261126.md` requires.
- The gate itself is new code; its own correctness is checked by its rules (missing
  receipt → FORFEIT), not by trust.

**Receipts:** `canonical/Immediate_Results/transfer_correctness_probe_20261202_v1.json` ·
`canonical/Immediate_Results/one_or_two_witness_generalization_probe_20261202_rerun_v1.json` ·
`canonical/runtime/frontier_three_factor_gate_v1.py` (run: `python3 -m canonical.runtime.frontier_three_factor_gate_v1`)