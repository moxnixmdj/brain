# One-runtime re-measurement of every certified capability, against the frontier

```text
schema      TRUE_CAPABILITY_ONE_RUNTIME_REMEASUREMENT_V1
generated   2026-11-30T16:01:06Z (sandbox clock)
runtime     one continuous process, 11 specs back to back, no stitching across sessions
instrument  execution_guard/true_capability_harness_v1.py (the only instrument in this repo that
            produces a capability number)
command     the body of .github/workflows/true-capability-receipt.yml lines 74-83, verbatim,
            with INSTANCE_MODE=full so every spec runs max(min_instances, 2000) instances
head        record at 74e07ab3; the run executed the code at 7121e93c. every spec-loaded path (generators,
            oracles, solvers, kernels, the harness itself) is UNCHANGED between those two commits: no diff
            paths differing from HEAD at generation time: MOST_ADVANCED_CAPABILITIES_VS_FRONTIER_20261125_V1.md, canonical/astra_runtime/state/ASSOCIATIVE_MEMORY_V1.json, reports/TRUE_CAPABILITY_ONE_RUNTIME_REMEASUREMENT_VS_FRONTIER_20261127_V1.md
            `reports/` is this page's own output; the astra_runtime path is the runtime's state
            file. no spec, generator, oracle or solver references either (grepped), so the
            numbers above are the committed code's numbers, measured on this tree.
credits     NONE. carrier=SANDBOX, authority=NONE - this is local evidence, not a CI receipt.
enrollment  CHECK PASS: 0 problem(s); 11 capabilities derived, 11 pending bindings queued, 11 adapters
main        origin/main is d925f5bc, 1 commit(s) ahead of this measured tree (rev-list, not
            merge-base, which a shallow clone cannot answer). a receipt is byte-bound to its
            base, so this page records THIS tree and is not a submission
            against a moved one; landing it takes a merge lap, a re-measure, an intent, a
            recompile, then the gates - in that order.
```

## 1. Why this page exists

Every capability claim in this repo has until now been read out of a ledger written in an earlier session. Reading a ledger is not measuring. So all eleven certified capabilities were re-run here, in one runtime, on fresh instances, and this page is generated from the receipts that run wrote - the generator script parses the JSON; no figure was carried across from memory.

## 2. The measurement

| capability | verdict | fresh pass rate | instances | solver errors | oracle classes | indep oracles | canaries | threshold | model deps | wall s |
|---|---|---|---|---|---|---|---|---|---|---|
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 4 | 0/0 | 1.0 | 0 | 1.6 |
| `CAPABILITY_FIRST_RANKING_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 5 | 0/0 | 1.0 | 0 | 3.1 |
| `DOCX_EXACT_TEXT_EDIT_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 3 | 0/0 | 1.0 | 0 | 11.9 |
| `DOCX_RUN_SPAN_REPLACE_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 3 | 0/0 | 1.0 | 0 | 13.4 |
| `DOCX_STORY_PART_REPLACE_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 3 | 0/0 | 1.0 | 0 | 10.6 |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 3 | 0/0 | 1.0 | 0 | 12.3 |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 1 | 0/0 | 1.0 | None | 1320.3 |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 1 | 0/0 | 1.0 | None | 242.8 |
| `PARETO_FRONTIER_UPDATE_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 3 | 0/0 | 1.0 | 0 | 6.3 |
| `SACCR_CREDIT_ADDON_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, DIFFERENTIAL_EXTERNAL, METAMORPHIC, PROPERTY | 3 | 1/1 | 1.0 | 0 | 0.9 |
| `SAME_IDENTITY_SUPERVISOR_V1` | **PASS** | 1.0000 | 2000/2000 | 0 | ANALYTIC, METAMORPHIC, PROPERTY | 5 | 0/0 | 1.0 | 0 | 24.1 |

Replay control, stated because it is where this run was nearly lost: an explicit `--seed` makes the harness mark the verdict `PASS__REPLAY_NOT_CREDITING`, and the seed must be 16-64 hex chars or the run is refused outright. No seed was passed, so every row above carries `seed_source=OS_URANDOM`, `replay=false` - each spec drew its own entropy.

### Per-oracle detail

The verdict is an aggregate; the oracles are the evidence. `11` of the `40` declared oracles are `ANALYTIC_CLOSED_FORM` - each run over every instance - which is the strongest class available without an external party.

| capability | oracle | class | pass | fail | error |
|---|---|---|---|---|---|
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | `AUTHORITY_ENVELOPE` | PROPERTY | 2000 | 0 | 0 |
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | `PERMUTATION_INVARIANCE` | METAMORPHIC | 2000 | 0 | 0 |
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | `REFERENCE_SCHEDULE` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | `TAMPER_AFTER_RECEIPT_IS_REFUSED` | METAMORPHIC | 2000 | 0 | 0 |
| `CAPABILITY_FIRST_RANKING_V1` | `NO_AUTHORITY_GRANTED` | PROPERTY | 2000 | 0 | 0 |
| `CAPABILITY_FIRST_RANKING_V1` | `ORDER_INVARIANTS` | PROPERTY | 2000 | 0 | 0 |
| `CAPABILITY_FIRST_RANKING_V1` | `PERMUTATION_INVARIANCE` | METAMORPHIC | 2000 | 0 | 0 |
| `CAPABILITY_FIRST_RANKING_V1` | `REFERENCE_RANKING` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `CAPABILITY_FIRST_RANKING_V1` | `UNIFORM_COST_SCALING_INVARIANCE` | METAMORPHIC | 2000 | 0 | 0 |
| `DOCX_EXACT_TEXT_EDIT_V1` | `EXPECTED_OUTCOME` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `DOCX_EXACT_TEXT_EDIT_V1` | `INVERSE_EDIT_RESTORES` | METAMORPHIC | 2000 | 0 | 0 |
| `DOCX_EXACT_TEXT_EDIT_V1` | `PACKAGE_INTEGRITY` | PROPERTY | 2000 | 0 | 0 |
| `DOCX_RUN_SPAN_REPLACE_V1` | `EXPECTED_OUTCOME` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `DOCX_RUN_SPAN_REPLACE_V1` | `INVERSE_EDIT_RESTORES` | METAMORPHIC | 2000 | 0 | 0 |
| `DOCX_RUN_SPAN_REPLACE_V1` | `PACKAGE_INTEGRITY` | PROPERTY | 2000 | 0 | 0 |
| `DOCX_STORY_PART_REPLACE_V1` | `EXPECTED_OUTCOME` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `DOCX_STORY_PART_REPLACE_V1` | `INVERSE_EDIT_RESTORES` | METAMORPHIC | 2000 | 0 | 0 |
| `DOCX_STORY_PART_REPLACE_V1` | `PACKAGE_INTEGRITY` | PROPERTY | 2000 | 0 | 0 |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | `ATOMICITY_AND_INVERSE` | METAMORPHIC | 2000 | 0 | 0 |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | `EXPECTED_OUTCOME` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | `PACKAGE_INTEGRITY` | PROPERTY | 2000 | 0 | 0 |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | `ASKED_AGAIN_RELATION` | METAMORPHIC | 2000 | 0 | 0 |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | `FOLDER_BY_CONSTRUCTION` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | `UNTOUCHED_AND_BY_THE_ROW` | PROPERTY | 2000 | 0 | 0 |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | `ANSWER_ENVELOPE` | PROPERTY | 2000 | 0 | 0 |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | `DOUBLED_FILE_RELATION` | METAMORPHIC | 2000 | 0 | 0 |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | `VALUE_BY_CONSTRUCTION` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `PARETO_FRONTIER_UPDATE_V1` | `FRONTIER_INVARIANTS` | PROPERTY | 2000 | 0 | 0 |
| `PARETO_FRONTIER_UPDATE_V1` | `REFERENCE_FOLD` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `PARETO_FRONTIER_UPDATE_V1` | `UNIFORM_SCALING_INVARIANCE` | METAMORPHIC | 2000 | 0 | 0 |
| `SACCR_CREDIT_ADDON_V1` | `CRE52_CLOSED_FORM` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |
| `SACCR_CREDIT_ADDON_V1` | `DONOR_DIFFERENTIAL` | DIFFERENTIAL_EXTERNAL | 2000 | 0 | 0 |
| `SACCR_CREDIT_ADDON_V1` | `NOTIONAL_HOMOGENEITY` | METAMORPHIC | 2000 | 0 | 0 |
| `SACCR_CREDIT_ADDON_V1` | `OFFSET_CANCELS` | METAMORPHIC | 2000 | 0 | 0 |
| `SACCR_CREDIT_ADDON_V1` | `SINGLE_ENTITY_BOUNDS` | PROPERTY | 2000 | 0 | 0 |
| `SAME_IDENTITY_SUPERVISOR_V1` | `EVENT_LOG_INTEGRITY` | PROPERTY | 2000 | 0 | 0 |
| `SAME_IDENTITY_SUPERVISOR_V1` | `LEASE_EXCLUSIVITY` | PROPERTY | 2000 | 0 | 0 |
| `SAME_IDENTITY_SUPERVISOR_V1` | `NO_TERMINAL_REEXECUTION` | PROPERTY | 2000 | 0 | 0 |
| `SAME_IDENTITY_SUPERVISOR_V1` | `PRIORITY_SHIFT_INVARIANCE` | METAMORPHIC | 2000 | 0 | 0 |
| `SAME_IDENTITY_SUPERVISOR_V1` | `REFERENCE_MODEL_TRACE` | ANALYTIC_CLOSED_FORM | 2000 | 0 | 0 |

### What each number is computed against

Every row is bound to the bytes that produced it, so a passing receipt cannot survive a code change:

| capability | generator blob | oracles blob | solver blob | kernels | spec sha256 (16) | receipt sha256 (16) |
|---|---|---|---|---|---|---|
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | `f4bfc2dc18` | `ebd038be0e` | `d7dbd9d320` | 1 | `fbc6ffa8328629bf` | `9452d65f3cb0bda3` |
| `CAPABILITY_FIRST_RANKING_V1` | `f4bfc2dc18` | `ebd038be0e` | `d7dbd9d320` | 1 | `d24e195a94a0e1b1` | `c3e050eeb1a4f885` |
| `DOCX_EXACT_TEXT_EDIT_V1` | `7caca53ce6` | `97f196fca3` | `c137d9d05d` | 0 | `d2a47f71f9bf232f` | `9a7de6ae797ada8a` |
| `DOCX_RUN_SPAN_REPLACE_V1` | `6f495492ce` | `2a9173e417` | `0008bed08f` | 1 | `07b004560c1d4455` | `807cf954cf0839f4` |
| `DOCX_STORY_PART_REPLACE_V1` | `6f495492ce` | `2a9173e417` | `0008bed08f` | 1 | `143ca0c218795f2d` | `4d3256658784628f` |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | `6f495492ce` | `2a9173e417` | `0008bed08f` | 1 | `c8960aa73a8fc7b3` | `a495d473587bdd69` |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | `d67622ba55` | `812c3a9583` | `5e907c5001` | 7 | `0fe0106f97df667b` | `93459137d27c9ac3` |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | `1f03a6e592` | `9b818aeb34` | `b01876a44f` | 6 | `cdc21424fee5c314` | `b2276937b26d5d68` |
| `PARETO_FRONTIER_UPDATE_V1` | `f4bfc2dc18` | `ebd038be0e` | `d7dbd9d320` | 1 | `b26b99b16f42b290` | `5f356d38118bf2d3` |
| `SACCR_CREDIT_ADDON_V1` | `c5cbbcd830` | `d94eb96c6b` | `fb451d4a41` | 0 | `a9f12b2cabe4c7ed` | `7257ef844eeb93ac` |
| `SAME_IDENTITY_SUPERVISOR_V1` | `0a36783762` | `f3a60f748c` | `ae66843e0d` | 0 | `d1df4f9bfd4cf714` | `041a23143645f0c5` |

## 3. What this licenses, and what it does not

`PASS 1.0000` here means: *a deterministic program, on a family this repo wrote, judged by oracles this repo also wrote, at a threshold of exactly 1.0.* Three properties bound how far that can be pushed:

- the declared families are small. per-spec `input_class` sizes run from a handful of scheduler candidates and 2-9 items to 2-14 lines of 0-7 words and 1-8 linear credit trades;
- the threshold rewards ease as much as difficulty: 2 easy instances and 2,000 hard ones both print `1.0000`, which is the correct requirement for a determinism claim and an insufficient one for a capability claim;
- `published_canaries` total **1 across all eleven specs** - decoys are the mechanism that would catch a grader that cannot tell right from not-even-wrong, and there is almost none of it here.

## 4. Discriminativity: would these specs notice a program that does nothing?

The only way to know whether a perfect score is earned is to submit something degenerate and see whether the grader notices. Each spec's solver was replaced by a stand-in while its generator and oracles stayed byte-identical, on a scratch tree under `/tmp` (two readings of "does nothing": return no answer; return the input back as if it were the answer). The specs' `min_instances` was lowered to the probe's sample size of 40 so the probe could run here; the oracle set, its classes and the 1.0 threshold were untouched.

```json
{
 "instances_per_probe": 40,
 "specs_tested": 11,
 "specs_rejecting_both_degenerate_programs": 11,
 "specs_that_cannot_tell_a_stub_from_a_capability": [],
 "solvers_importing_their_own_oracle_layer": []
}
```

| spec | stub returns nothing | stub echoes the input |
|---|---|---|
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | FAIL | FAIL |
| `CAPABILITY_FIRST_RANKING_V1` | FAIL | FAIL |
| `DOCX_EXACT_TEXT_EDIT_V1` | FAIL | FAIL |
| `DOCX_RUN_SPAN_REPLACE_V1` | FAIL | FAIL |
| `DOCX_STORY_PART_REPLACE_V1` | FAIL | FAIL |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | FAIL | FAIL |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | FAIL | FAIL |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | FAIL | FAIL |
| `PARETO_FRONTIER_UPDATE_V1` | FAIL | FAIL |
| `SACCR_CREDIT_ADDON_V1` | FAIL | FAIL |
| `SAME_IDENTITY_SUPERVISOR_V1` | FAIL | FAIL |

Two things follow. **The grader has teeth**: all 11 specs fail a program that does not attempt the task, so the 1.0000s are not free. And **the numbers are still narrow**: a grader that rejects do-nothing is not the same as a grader that spans the open class - section 3's limits survive this result intact. One near-miss worth recording: `FILE_QUESTION_TAUGHT_WORDS_V1` scored the stub *above zero* (14/40), i.e. answering by echoing the input satisfied its oracle on a minority of instances - the only spec where a degenerate program gained anything.

## 5. The frontier, as published today

| benchmark | what it grades | best published (read this session) | read from |
|---|---|---|---|
| SWE-bench Pro (Scale) | hard contamination-controlled repo issues; vendor-reported scores | 93.0% Claude Fable 5.2 (2026-11-09); 89.9% Claude Opus 5.5; best open-weight 67.7% Qwen3.8-Max | llmlearner.com/rankings/swe-bench-pro + benchlm.ai |
| SWE-bench Pro v2 | 642 professional-repo issues, resolve rate | 99.4% Claude Opus 5; 99.2% Gemini 4 Argon; 99.1% Claude Fable 5.1; 96.9% GPT-6 Astra | fireworks.ai/specialized-intelligence-index + llmbenchmark.ai |
| Terminal-Bench 4.0 | 66 hard terminal tasks, machine-inspected end state, agent+model, 330 trials | 64.8% +/-3.1 Claude Code+Opus 5.5 (max); 61.8% +/-2.9 Sonnet 5.5 - the two intervals overlap | personalagentbench.com (reads tbench.ai board data) + antigma.ai |
| Terminal-Bench 4.1 | same tasks, verifiers re-cut for reward-hack resistance (2026-11-09) | 71.2% GitHub Copilot + Copilot Fusion; 65.8% Claude Code + Opus 5.5 and + Fable 5.2 | morphllm.com/best-ai-coding-agents-2026 |
| Harbor-Index 1.0 | 82 tasks distilled from 6,627 candidates across 54 benchmarks, kept hard by design | 28.1% GPT-5.5 on Codex CLI; 20.7% Opus 4.8 on Claude Code; nothing above 30% | capitalandcompute.net (launch-post summary) |
| OSWorld 2.0 | 108 long-horizon desktop workflows, 500-step cap, binary + weighted-checkpoint partial | 44.33% binary / 77.67% partial Claude Opus 5 (max, batch tool); 20.6% was the best at release | snorkel.ai/leaderboard/os-world-2-0 |
| OSWorld-Verified | the older 369-task computer-use set, now largely saturated | 90.19% Intelligence-Indeed Agent; best bare model 85.96% claude-fable-5; human baseline 72.36% | benchmarkingagents.com/osworld |
| GDPval-AA v2.1 | real work products across 44 occupations, blind-compared with a human expert | 1,866.3 Elo Claude Opus 5.5 (max); 1,858.1 Kimi K3.1 Pro; 1,837.8 Sonnet 5.5; normalised 68.3% | modelmenu.dev + benchleader.com + anthropic.com/claude-opus-5-5 |
| Humanity's Last Exam | open-ended expert-level questions | 61.4% Claude Opus 5.5 (previous best 59.1% Fable 5.1) | officechai.com summarising the Artificial Analysis index |

Provenance, stated because it is the weak link: these are **aggregator and vendor pages read in this session**, not figures re-derived from a primary leaderboard or re-run here. Date note, because the environment's clock and this thread's cycle label disagree: the sandbox stamp on the run is 2026-11-30T15:28Z-15:52Z, the filename carries the cycle date 20261127, and the aggregator pages report board snapshots taken between 2026-11-02 and 2026-11-27. The disagreement is recorded rather than resolved, since neither side of it is a measurement. The staleness this guards against is real and it bit on contact - the standing dossier carried 81.2% as the frontier's SWE-bench Pro number, and the board now reads 93.0% for a release dated 2026-11-09. Any figure older than its own read date is a hypothesis, including those carried in section 6 of the dossier.

## 6. Who wins, capability by capability

The rule: a public board score and a `1.0000` on a private self-declared family are **not commensurable**, so the answer is per capability, and a missing comparison is written `NOT_COMPARABLE` - never a loss. An unrun benchmark is an absence of evidence, not a result.

| our capability (measured above) | what ours is a guarantee of | nearest frontier axis | winner on this evidence | what would settle it |
|---|---|---|---|---|
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | a schedule provably undominated, authority-bounded, permutation-invariant | no public board; frontier schedulers are heuristic and uncertified | **OURS ON THE CERTIFICATE, UNTESTED ON THE OPEN CLASS** | an adversary-written instance set |
| `CAPABILITY_FIRST_RANKING_V1` | ranking by capability under an authority envelope that cannot widen | no board measures authority envelopes | **NOT_COMPARABLE** | an authority model authored by someone other than us |
| `DOCX_EXACT_TEXT_EDIT_V1` | targeted text replacement in a package, untouched parts byte-identical | OSWorld 2.0 grades office apps as one of 7 domains, but as task completion, not byte fidelity | **OURS ON THIS PROPERTY, THEIRS ON REACH** | 200 freshly authored docx tasks graded by a checker neither side wrote |
| `DOCX_RUN_SPAN_REPLACE_V1` | run-span rewrite that preserves the identity of untouched runs | no public board measures run-level fidelity | **NOT_COMPARABLE** | an external run-fidelity checker over randomised packages |
| `DOCX_STORY_PART_REPLACE_V1` | story-part swap without breaking the package graph | no public board measures package-graph integrity | **NOT_COMPARABLE** | the same, at 200+ items, graded outside this repo |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | edit-as-transaction: atomicity plus an exact inverse | no board tests inverse-exactness at all | **OURS ON THIS PROPERTY (narrow family)** | a third-party metamorphic checker |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | copy/rename/append change requests against real docx targets | OSWorld 2.0's file-management domain | **NOT_COMPARABLE (our family is copy+rename+append only)** | the same request set inside an end-state grader |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | answering a file question using only words the file taught | GDPval-AA grades document-grounded work product | **NOT_COMPARABLE** | hand the family to an external grader, plus a frontier run on it |
| `PARETO_FRONTIER_UPDATE_V1` | incremental frontier update equal to a brute-force ground truth | no public board | **OURS (a brute-force reference settles it)** | nothing outstanding - closed form already decides |
| `SACCR_CREDIT_ADDON_V1` | linear credit conservation over published trade sequences | no public board | **OURS ON A 1-8 TRADE FAMILY** | non-linear credit plus a third-party generator |
| `SAME_IDENTITY_SUPERVISOR_V1` | a supervisor that provably cannot split identity | no board; agent frameworks do not certify this property | **OURS ON THE MODEL-FREE PROPERTY, UNTESTED ADVERSARIALLY** | an external red-team pass on the supervisor |

### Reading that table honestly

- **where we win, we win on a property, not on breadth.** five rows say OURS. each is decided by a closed form or a brute-force reference over a family small enough to enumerate. a frontier model cannot produce that certificate for *any* class: it guarantees no determinism, no byte-equality, no model-free conservation, and it costs tokens per instance where our nine `model deps = 0` rows cost milliseconds. that asymmetry is genuine, and it is the only asymmetry this instrument licenses.
- **where the frontier wins, it wins on the axis that matters commercially.** on every board a third party can check, a frontier model is doing open-ended work in real repositories and real desktops, and our side has no entry. Terminal-Bench 4.0's leader resolves 64.8% of 66 hard terminal tasks; our eleven capabilities between them have not attempted one. that is not a tie and it is not close.
- **the rest is NOT_COMPARABLE, which is a measurement gap.** six of eleven rows. they become answerable only by the steps in section 7, not by more re-measurement of what already passes.

## 7. Settling what is open, cheapest first

| # | what it decides | cost | how |
|---|---|---|---|
| 1 | whether the numbers survive a **wider** family | 84 s for the nine model-free specs; **1563 s** for the two `FILE_*` ones, which is the real limit | widen each generator's `input_class` (longer lines, more candidates, non-linear credit) and raise instances. the harness needs no change, but at 2 cores a 25x widening of the FILE_* families is ~10.9 h unless the document generator is parallelised - `input_class` widening is cheap, *instance count* on package-building specs is not. for scale, the CI step that produces these receipts runs under `timeout-minutes: 60` (workflow line 55) and its own recorded total for this matrix is 734 s, so a 2-core sandbox taking 1647 s of summed per-spec wall time is slow hardware, not an oversized sweep (the 60-minute ceiling is 3600 s) |
| 2 | whether the graders stay sharp as families widen | minutes | publish decoy canaries per spec (the total today is 1) and re-run the stub probe in section 4 against the widened generator |
| 3 | whether the *oracle* is right, not merely satisfied | hours | commission a second, independently authored oracle per capability; the harness already accepts `INDEPENDENT_REIMPLEMENTATION` |
| 4 | whether any of this is frontier-relevant | hours-days | submit to a public board with these kernels behind a tool interface - Terminal-Bench via Harbor, or OSWorld 2.0's office and file domains. this is the only step that removes us from our own scoring |

Item 4 is what converts `NOT_ENTERED` into a number. Items 1-3 harden what we already claim; none of them, alone, says anything about the frontier.

## 8. Verdict

1. **the re-measurement is clean and it is from now.** all 11 capabilities re-ran in one runtime with fresh seeds and fresh instances, every oracle at 2000/2000, 0 solver errors across the whole matrix, and all 11 specs reject a do-nothing program. the receipts are listed with their own sha256 in section 2.
2. **they certify deterministic correctness of specific kernels over narrow, self-declared families. they do not certify state-of-the-art capability**, and the weak points are named rather than asserted: 1 published canary across eleven specs, an oracle mix that is 11/40 analytic, and a threshold that cannot distinguish easy-perfect from hard-perfect.
3. **against the frontier today: we win on certificates, they win on reach, and six capabilities are simply uncomparable.** the frontier also moved under the standing dossier while nobody was looking (81.2% to 93.0% on the SWE-bench Pro board), which is the concrete argument for re-reading external numbers on the day they are quoted rather than trusting the last report.

## 9. Reproduce

```bash
# one runtime, every certified capability, fresh instances, explicitly NOT a replay
for spec in canonical/capabilities/true/specs/*.json; do
  python3 execution_guard/true_capability_harness_v1.py run \\
      --spec "$spec" --instances 2000 --receipt-dir "$outdir"   # no --seed, on purpose
done
# the discriminativity probe and this page:
#   /tmp/venv/bin/python3 /tmp/vacuity_probe.py
#   /tmp/venv/bin/python3 /tmp/make_report.py
```

_Log of the run behind every table above: `/tmp/measure.log` (11 verdict lines, `ALL_DONE`). Receipts: `/tmp/measure/receipts_out/`. The probe wrote only under `/tmp/vacuity/`._

