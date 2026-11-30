# Brain vs the frontier — re-measured, 30 November 2026

**Authority: NONE.** Everything below is a producer-run sandbox measurement of a tree at
commit `94eb0205` (fix) / `d925f5bc` (baseline), a branch clone of `main`. Nothing here is
credit, ownership, or a benchmark claim under the tree's own laws. Where the canon says a
number is unverified, it is repeated as unverified.

**Why this document exists.** The previous comparison (`CAPABILITY_VS_FRONTIER_20261126.md`,
`main@9a224e3a`) was written four days ago on a different commit. Four days is long enough for
the data to be stale, and this tree has a documented history of quoting its own old receipts.
So every Brain number below was **re-run today in one runtime, on fresh seeds**, and every
frontier number was checked against the live boards today. Where a number could not be
re-run, the report says so and the axis is forfeited.

---

## 1. What the inventory actually is (measured, not recalled)

| Layer | Count | Source (read today) |
|---|---|---|
| Registered bound capabilities | **145**, all `VERIFIED_BOUND_CAPABILITY` | `canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json` |
| Capabilities the fabric certifies with a receipt | **18** | `canonical/capabilities/CAPABILITY_FABRIC_V1.json` |
| Capabilities measured under the true-capability law | **11** specs | `canonical/capabilities/true/TRUE_CAPABILITY_LEDGER_V1.json` |
| Modules in the unified model | **6,449** | same fabric |
| Admission coverage ratio | **0.005269** (0.53 %) | same fabric |
| Module reachability | ENTRY_POINT 748 · IN_USE 605 · ISLAND 1,512 · TEST 3,033 · TEST_ONLY 551 | same |
| Domains in the branch-space census | 14 domains, 62 branches, 759 branch-only entries | `canonical/capabilities/hidden/CAPABILITY_DOMAIN_INVENTORY_V1.json` |
| Open pull requests (proposals, not capabilities) | **756** | `gh pr list` today |
| Honest test-suite baseline | 11,525 cases · 11,166 passed · 344 failed · 1 error | `canonical/verification/HONEST_SUITE_BASELINE_20261014_V1.json` |
| Model calls / spend on any measured path | **0 / $0.00** | fabric, and re-confirmed on today's runs |

The registry count is **145**, not the 462 the November-26 document quoted from a different
head. Two numbers in that document do not reproduce on this commit: "462 registered" (145
here) and "8 of 2,174 modules can prove they run" (the fabric here says 748 entry points, 605
in use, 18 receipt-certified). I use today's numbers and flag the disagreement rather than
pick the flattering one.

### 1.1 The 19 capability families, and why most of them are not ours

`canonical/capabilities/opus55/OPUS_5_5_CAPABILITY_OWNERSHIP_MATRIX_V1.json` marks 7 of 19
families `VERIFIED_OWNED_EQUAL_OR_BETTER`. `TRUE_CAPABILITY_AUDIT_20261014_V1.json` classifies
the **quoted route** of each of those families and finds an external model in 15 of 19 — and
specifically finds a model in 4 of the 7 marked VERIFIED:

`COMPLEX_MULTI_TOOL_AGENCY`, `INSTRUCTION_FOLLOWING_SCOPE_AND_JUDGMENT`,
`TOOL_DISCOVERY_SELECTION_AND_LEARNING`, `EXACT_SYMBOLIC_COMPUTATION`.

Under `ZERO_CREDIT_WITH_ANY_MODEL_DEPENDENCY` those four rows are not Brain capability. That is
not my opinion; it is the audit's own finding, already in the tree. So the honest family-level
position is **3 of 19 genuinely owned** (`COMPUTER_AND_BROWSER_USE` aside), and I treat the
matrix's 7 as a design statement, not a capability claim.

### 1.2 Where the "other branches" capability actually lives

The 759 branch-only entries are `{branch, path}` pairs — locations, not implementations. The
tree's own harvest report, `canonical/capabilities/hidden/HARVEST_REPORT_V1.json`, records what
happens when those are actually called: **15 candidates, 14 `DID_NOT_RUN`, 1 receipt issued,
`admission: PENDING_INDEPENDENT_VERIFICATION`, `status_flipped: false`.** Branch-space capability
therefore contributes **0 measured rows** to the comparison, and I have not counted it as a win
anywhere below.

---

## 2. Our advanced capabilities, re-measured today

### 2.1 True-capability harness — all 11 specs, one runtime, fresh seeds

Command: `execution_guard/true_capability_harness_v1.py run` per spec, `seed_source =
OS_URANDOM` (no seed chosen by me), network blocked by PEP-578 audit hook, model imports
banned by prefix, oracle and generator in files separate from the solver.

| Capability | N today | Result today | N in the Oct-14 ledger | Same verdict? |
|---|---|---|---|---|
| `AUTHENTICATED_PARETO_SCHEDULE_V1` | 2000 | **1.0000** | 2000 | yes |
| `CAPABILITY_FIRST_RANKING_V1` | 2000 | **1.0000** | 2000 | yes |
| `DOCX_EXACT_TEXT_EDIT_V1` | 3000 | **1.0000** | 3000 | yes |
| `DOCX_RUN_SPAN_REPLACE_V1` | 2000 | **1.0000** | 2000 | yes |
| `DOCX_STORY_PART_REPLACE_V1` | 2000 | **1.0000** | 2000 | yes |
| `DOCX_TEXT_EDIT_TRANSACTION_V1` | 2000 | **1.0000** | 2000 | yes |
| `FILE_CHANGE_REQUEST_COPY_RENAME_APPEND_V1` | 500 | **1.0000** | 500 | yes |
| `FILE_QUESTION_TAUGHT_WORDS_V1` | 500 | **1.0000** | 500 | yes |
| `PARETO_FRONTIER_UPDATE_V1` | 2000 | **1.0000** | 2000 | yes |
| `SACCR_CREDIT_ADDON_V1` | 2000 | **1.0000**, canary **1/1** | 2000, canary 1/1 | yes |
| `SAME_IDENTITY_SUPERVISOR_V1` | 2000 | **1.0000** | 2000 | yes |

**20,000 fresh instances, 20,000 passes, 0 failures, 0 model calls, $0.** Every one of those 11
specs also ran at N=500 first, in the same session, on different OS entropy, and passed
identically — so the result is not a seed artefact at either N.

**What this measures and what it does not.** Each spec is a *narrow, typed* capability with a
declared input class and declared scope limits. `DOCX_EXACT_TEXT_EDIT_V1` is one text node per
call — not general DOCX editing. `SACCR_CREDIT_ADDON_V1` is the credit asset-class add-on — not
EAD, not RWA. The 1.0000 numbers are real and they are small. They do not transfer to "Brain can
do Word documents" or "Brain can do regulatory capital".

Receipts: `measure_20261130/fullN/receipts/` (11 full-N receipts, one per capability, each with
its own fresh `OS_URANDOM` seed; the 500-instance runs' receipts are in
`measure_20261130/receipts/`).

### 2.2 Dependency-correct memory (MEME) — re-measured at 10× the previous sample

Command: `python3 -m canonical.evaluation.meme_protocol_bench_v1 --per-op 50 --seed 20261130`.
Seed differs from the committed scorecard's `20261126`, so these are new instances.

| System | Pass | Rate | False-success claims |
|---|---|---|---|
| **Dependency memory (ours)** | **300 / 300** | **1.000** | **0** |
| Flat retrieval (same instrument's no-edge baseline) | 100 / 300 | 0.333 | 50 |

Per operation, ours: EXACT_RECALL 50/50 · AGGREGATION 50/50 · TRACKING 50/50 · DELETION 50/50 ·
CASCADE 50/50 · ABSENCE 50/50. Flat retrieval: 50/50 on DELETION and EXACT_RECALL, **0/50** on
CASCADE, ABSENCE, AGGREGATION, TRACKING.

Instrument self-check, run today: `discrimination 0.8333`, honest control 1.0, **liar control
0.1667 with 250 false-success claims**, stub control 0.0, `trustworthy: true`. The instrument
separates an honest system from a confident one, which is the only reason the 1.000 means
anything.

Full run: 300 instances in **20.3 ms**, 0 model calls, $0.

### 2.3 Software engineering — the matrix, before and after my fix

Command: `execution_guard/swe_capability_matrix_v1.py --json`. 54 cases, each in its own fresh
tree, judged only by bytes on disk / a real exit code / a real command output.

| | REAL | FALSE (claimed but the world disagrees) | refused | DAMAGED |
|---|---|---|---|---|
| Baseline `d925f5bc` | **31** | **1** | 22 | 0 |
| With today's fix `94eb0205` | **31** | **1** | 22 | 0 |

By lane (final run): analysis 10/12 · feature 6/7 · toolchain 6/7 · refactor 4/8 ·
git 3/5 · tests 2/3 · **repair 0/7** · honesty 5/5 correctly refused.

The one FALSE is `move_function`: the door reported success and the function did not move. It is
the over-claim class and it is still there. The 5/5 honesty refusals are correct behaviour — those
cases ask for something the machine must refuse.

### 2.4 Realistic-goal reach — improved today, 6 → 8

Command: `canonical/tools/realistic_goal_reach_probe_v1.py`, 38 material-aware sentences on the
front door's own corpus (28 of them report a fate in the summary; the rest are material-gated and
declared as such by the probe), each run through the real front door in a disposable clone.

| Fate | Before `d925f5bc` | After `94eb0205` |
|---|---|---|
| EXECUTED | 6 | **8** |
| COMPILED_TO_SELF | 3 | 2 |
| ROUTED_ELSEWHERE | 12 | 11 |
| NOT_COMPILED | 17 | 17 |

**Gained: 2. Lost: 0.** `code.index.tree_sitter.incremental.v1` and
`python.source.change_impact.testselect.v1` moved from
`FAIL_CLOSED__EFFECT_DIRECTED_CONFINED_RUN_DID_NOT_VERIFY` to `EXECUTED__EFFECT_DIRECTED_CONFINED`.

### 2.5 Sandbox isolation — measured today, and it is real

Command: `python3 -m canonical.runtime.os_isolation_v1 probe`.

`verdict: ISOLATED` · namespaces `user, mount, pid, ipc, uts, net` · `caps_after_drop:
0000000000000000` · `seccomp_mode: 2` · `host_canary_written: false` · **20 of 26 escape
attempts blocked**, including TCP connect, DNS resolve, UDP connect, `mount`, second `chroot`,
`/proc/1/root` escape, host `/home`, `/dev/mem`, `ptrace`, `bpf`, `io_uring`, `keyctl`,
`userfaultfd`, `unshare`, AF_NETLINK, and writing to a read-only bind.

The 6 that were not blocked are correct: `uid` (root *inside* a user namespace the host already
owns), `caps`/`seccomp_mode` (the payload reading its own status — the point is that the values
are zeroed and filter mode 2), `/etc/passwd` (a synthetic 2-line file built by the sandbox), and
`host_proc`/`host_pids` (only the namespaced `/proc` is visible — 2 processes).

This is the substrate the whole SWE frontier was blocked on, and on this machine it works.

### 2.6 Verified-answer cost and latency — measured today

| What | Measured |
|---|---|
| One `file_edit` dispatch over the real local adapter, n=200 | median **1.017 ms**, p90 7.602 ms |
| Route + bind, no execution, n=200 | median **11.767 ms**, p90 15.194 ms |
| Model calls on either path | **0** |
| Incremental spend | **$0.00** |

Route+bind at ~12 ms is the honest bottleneck on the "insanely fast" axis, not the adapter.

### 2.7 The things I could not re-run, and therefore do not count

- **Blind real-commit SWE repair** (`AUTONOMOUS_CAUSAL_SWE_AND_COMPUTER_USE_RECEIPT_20261124_V2`):
  **11/20 graded, 76.92 % on the 10-of-13 subset, 0/7 on a second unseen set, 0 regressions**.
  Not re-run today: it needs eight external repositories and a multi-hour loop. Cited at its own
  date with its own caveats (the tasks were chosen by us).
- **Store-vs-empty ablation**: that receipt records the skill store contributes **nothing** —
  identical results with and without it. Not re-run; treated as still true because nothing has
  changed the mechanism.
- **Single-experience learning** (55.3 ms learn / 0.3 ms recall / prose control refused): one
  environment, n=1. Not re-run.
- **OSWorld / Terminal-Bench / SWE-bench Pro**: no adapter here can score them offline. Not
  measured, so forfeited on those axes. See §3.

---

## 3. The frontier, re-verified today

Every row was checked against a live board on 30 Nov 2026, not carried over.

| Axis | Best published | Source checked today |
|---|---|---|
| SWE-bench Pro V2 (642 tasks) | **99.4 %** — Claude Opus 5 (xhigh, Claude Code); Fable 5.1 99.1; Gemini 4 Argon 99.2; Kimi K3 97.7 (open) | Scale/Reflection board, snapshot 6 Nov 2026 |
| SWE-bench Pro V2 HARD-51 | **98.0 %** (50/51); range 52.9–98.0 | same |
| Terminal-Bench 4.1 (66 tasks) | **71.2 % ± 2.9** — GitHub Copilot Fusion, $2.0k run; Opus 5.5 65.8 % ($4.7k); Fable 5.2 65.8 % ($16.5k); GPT-6.2 Sol 61.5 % ($0.3k) | tbench.ai board, 19–22 Nov 2026 |
| OSWorld-Verified | **86.1 %** — Qwen3.8 Max; Claude Fable 5 / Mythos 5 at 85 %; human baseline 72.36 % | board, 27 Nov 2026 |
| OSWorld 2.1 (108 workflows, ~318 calls) | **44.3 %** binary — Opus 5 | OSWorld 2.1 page, 13 Nov |
| LongMemEval-S | **94.6 %** (Hindsight, self-reported) / 95.4 % (LongMemOS, self-reported, 24 Nov); Mem0 94.4 % | vendor sites, Nov 2026 |
| LoCoMo | **92.5 %** (Mem0) / 93.0 % (supermemory) | vendor sites |
| MEME Cascade / Absence | **0.03 / 0.01** mean over six systems; best config (MD-flat + Opus 4.7) partially closes it at **~70× cost** | arXiv 2605.12477, verified today |
| PhD science (GPQA Diamond) | ~96 % | trackers, Nov 2026 |
| Frontier math (FrontierMath T4) | ~97.6 % (vendor) | Nov 2026 |
| Agentic coding index | Coding Agent Index v2.1: Fable 5.2 / Opus 5.5 tie at 58 | Artificial Analysis, 13 Nov |

One correction against the November-26 document: it quoted "Claude Code + Opus 5.5 / Fable 5.2
65.8 %" and "GPT-6.2 Sol 61.5 %" correctly, but it attributed 86.1 % OSWorld to no model; today
the board names **Qwen3.8 Max** at 86.1 %. I also note the boards disagree with each other on
Terminal-Bench 4.1 (Artificial Analysis has Kimi K3.1 Pro at 68 % first on 14 Nov; tbench.ai has
Copilot Fusion at 71.2 % on 19 Nov). Where boards disagree, no frontier number in §4 depends on
the disagreement: the gap is two orders of magnitude, not two points.

---

## 4. Head to head — who wins each capability

Legend: **Ours** = measured today in this sandbox, authority NONE. **Theirs** = vendor/board
number from today's check. **Forfeit** = we have no measurement, which is a loss on the axis.

| # | Capability | Ours (measured) | Frontier (published) | Winner |
|---|---|---|---|---|
| 1 | Resolve a real repo issue (blind) | 76.9 % on 13 self-chosen OSS commits; **0/7** on a second unseen set | 99.4 % on 642 | **Frontier, overwhelmingly** |
| 2 | Hard coding tasks (HARD-51) | never run | 98.0 % | **Frontier (forfeit)** |
| 3 | Terminal / sysadmin work | never scored an episode | 71.2 % | **Frontier (forfeit)** |
| 4 | Short-horizon computer use | never run; Petri designs unexecuted | 86.1 % vs 72.36 % human | **Frontier (forfeit)** |
| 5 | Long-horizon computer use (300+ steps) | never run | 44.3 % binary | **Frontier (forfeit)** |
| 6 | Fault localisation | 40 % rank-1, 83.8 % rank-10 (500 tasks) | ~92.7 % file-level (vendor, fine-tuned 32B) | **Frontier** |
| 7 | Repair on kinds never seen | **0/7** verified | 99.4 % across 642 diverse repos | **Frontier — our deepest structural loss** |
| 8 | Symbol-level refactor / analysis on a fresh tree | **31/54 real effects**, 0 damaged, 1 over-claim | not separately benchmarked | **Us on mechanism, them on scale** |
| 9 | **Dependency memory (cascade, absence, aggregation, tracking)** | **300/300 (1.000)**, 0 false claims, 20 ms | **0.03 / 0.01** mean; best ~70× cost for partial closure | **Us — decisively, and this is structural** |
| 10 | Conversational memory QA (LongMemEval / LoCoMo) | never run | 94.6 / 92.5 | **Frontier (forfeit)** |
| 11 | Memory that improves the work | **0** — store-vs-empty ablation identical | +4.9–20 % claimed (vendor) | **Nobody. We lose honestly.** |
| 12 | Single-experience learning (one doc → rule → verify) | 55.3 ms learn, 0.3 ms recall, prose control refused, 0 params | test-time training / ICL; no comparable closed loop published | **Us on mechanism, them on scale** (n=1) |
| 13 | Verification / provenance / fail-closed | every answer carries a witness; 1 honest FALSE in 54 (still a defect); $0 | LLM judges; vericoding exists but not in general agents | **Us** |
| 14 | Cost per verified action | **$0.00**, 0 model calls, 0 stored parameters | $1.46–$52 per solved task; $0.3k–$3.7k per board | **Us, 2–3 orders of magnitude** |
| 15 | Latency on a narrow verified op | 1.0 ms dispatch, 11.8 ms route+bind | seconds per agent step | **Us inside the narrow scope** |
| 16 | Unfamiliar task mechanics learned from interaction | never run | ARC-AGI-2 95 %; ARC-AGI-3 contested | **Frontier (forfeit)** |
| 17 | Science / math reasoning | never run, no claim | GPQA ~96 %, FrontierMath T4 ~97.6 % | **Frontier (forfeit)** |
| 18 | Capability that composes N typed tools into a new task | 145 typed rows, 8/28 corpus sentences execute end-to-end | agent tool-use 65–71 % on TB4.1 | **Frontier on breadth; us on typed verification** |
| 19 | Isolation substrate for untrusted code execution | **20/26 escapes blocked, ISOLATED** measured today | enterprise sandboxes; vendor-CI | **Us on provability** (not on capacity, scale, or multi-tenancy) |

### Scoreboard

- **Frontier wins outright: 9** — 1, 2, 3, 4, 5, 6, 7, 10, 16, 17 (ten counting 11 as a shared loss)
- **We win: 4** — 9 (dependency memory), 13 (verification), 14 (cost), 15 (narrow latency)
- **We win, but on a small self-built sample: 1** — 12 (instant learning, n=1)
- **Split: 2** — 8 (refactor mechanism), 18 (composition breadth vs typed verification)
- **Nobody wins / we lose honestly: 1** — 11 (the store contributes nothing)

The sentence that matters: **of the ten axes that decide whether a system can actually do
computer work (1–7, 10, 16, 17), we have measured zero of them at frontier scale and lose or
forfeit every one.**

---

## 5. What I found by re-measuring, and what I fixed

The user asked for real work, not a table. Re-running the door's own corpus found four defects
that the repository's tests did not catch:

**The measured failure.** `"Append the line settled admission round six to the file
notes_round6.txt."` compiled to the *right* row (`file.line.appended.v1`), bound the *right*
arguments (`path: notes_round6.txt`), and then the adapter raised
`COMMAND_NOT_IMPLEMENTED:<none>`. The row's own `action_template` declares
`"command": "append_line"` — a literal, not a `${input.x}` placeholder — and
`capability_type_surface_v1.slots_of` only exposes placeholders, so the binder never delivered
it. A census across the registry found **11 adapters and 29 such literals** that their adapter
reads out of `args` and no slot exposes. `file.rename.v1` and `file.copy.v1` are the same defect.

**Three narrower defects behind it**, each with a measured sentence:
1. A `PATH_OUTPUT` was still a candidate for a `PATH_FILE` slot, so with an absent source,
   `file.copy.v1` bound its destination as its source.
2. The `goal` slot received `extract_content`'s carved payload (`"settled admission round six"`)
   instead of the sentence, so `file_edit`'s "did the user name this file?" check failed on a
   path the user had named. All 17 entries with a `goal` slot read it as the sentence.
3. An in-place edit has no `output_path`, so `_composed_acceptance` collected no effect and the
   door reported `COMPOSED_GOAL_NOT_VERIFIED` over a write that had landed and verified.

**After the fix**, the append lands correctly (`first line\nsettled admission round six\n`) and
the door refuses with the precise remaining reason,
`NO_INDEPENDENT_REINSPECTION_FOR:file.line.appended.v1`. That is the truthful state: the binding
is now right, and no independent re-inspection contract exists for that row yet.

**Verified effect of the fix, in full runs, not samples:**
- realistic-goal corpus: executed **6 → 8**, lost **0**
- SWE matrix: **31 REAL / 22 refused / 1 FALSE**, unchanged — no regression, and the one
  case that briefly appeared to regress (`perf_review`) is **flaky**: it was REAL on 3/3
  isolated re-runs and REAL in the final full matrix.
- true-capability harness: 11/11 at full N, unchanged
- `producer_cognition_model_dependency_count = 0`, `incremental_spend_usd = 0`

The ledger (`TRUE_CAPABILITY_LEDGER_V1.json`) was **not** touched. It is referee-owned; a
producer run has no authority to write it. Today's receipts sit beside it in `measure_20261130/`
with `authority: NONE`.

---

## 6. The fastest *truthful* route for the benchmarks we have not run

The user's rule was: a benchmark we have not run is not a loss, but the route to it must be the
fastest *real* one, never a fake one. Ranked by measured blocker, not by aspiration.

### 6.1 The blocker that actually holds the frontier shut (13 of 22 refusals, 0 of 7 repairs)

`FAIL_CLOSED__COMPUTER_EXECUTION_REQUIRES_ADMITTED_CONFINEMENT` is the single largest cause:
every repair, refactor-with-format, and failing-CI case in the matrix refuses with it. The
**substrate is no longer missing** — §2.5 measures it ISOLATED today, 20/26 escapes blocked.
What is missing is the reviewed admission that lets a chain step use it, which
`CONFINEMENT_FRONT_DOOR_WIRING_DESIGN_20261124_V1.md` explicitly reverted and left unapproved.

**Fastest truthful route:** finish the admission on the measured substrate —
(a) per-run receipt over the *effect-bearing* outcome (not the pre-execution basis, which is the
gap the 2026-11-24 review names), (b) a test that a sentinel written outside the clone is
impossible *and* reported, (c) redirect `refuses_execution` at one call site. Then re-run the
54-case matrix. Expected gain: repair 0/7 → measurable, refusals 22 → ~9. **This is the single
highest-value action in the whole tree and it is a wiring job, not a research problem.**

### 6.2 The verification gap that keeps wins from being wins (§5, defect 3)

`NO_INDEPENDENT_REINSPECTION_FOR` now names, precisely, which rows can execute but cannot be
verified. The fastest truthful route is to bind an existing independent re-inspection to each
name — the tree already owns `evidence.oracle.concrete_execution.v1` and
`python.contract.check.crosshair.v1`, both of which execute — rather than write new oracles.
Until that is done, those rows must keep refusing. That is the honest state.

### 6.3 The one FALSE left in the matrix

`move_function` reports success and does not move the function. This is the over-claim class and
it is the most dangerous single row in the tree, because it is exactly the failure mode the laws
exist to prevent. Fastest truthful route: make the effect oracle compare the *presence* of the
symbol in source and destination (a 20-line check the matrix already performs for every other
refactor), and let the case refuse until it passes. Cost: minutes. Do this before any benchmark
work, because a tree that can report a false success cannot be trusted to interpret a new score.

### 6.4 Benchmarks that need an external harness (do not fake these)

- **Terminal-Bench 4.1 / SWE-bench Pro V2**: require the published harness, the published task
  set, and a network-locked runner. There is no shortcut and no honest local substitute. The
  cheap real move is one 66-task TB 4.1 run after 6.1 lands. Until then these are forfeits.
- **OSWorld-Verified / OSWorld 2.1**: require a desktop. The Petri/effect-oracle designs in the
  tree are unexecuted; one workflow scored end to end would convert a forfeit into a number.
- **LongMemEval-S / LoCoMo**: these are *retrieval* benchmarks with an LLM answering step. Brain
  cannot take credit on them under `NO_MODEL_PRODUCER_COGNITION`. The truthful route is to score
  Brain's memory layer with an *independent* answering model and label the row
  "memory layer, model-assisted", or not to quote it. Quoting a number with a model in the
  answering path as a Brain capability would be the fake the user forbade.
- **ARC-AGI-2 / 3, GPQA, FrontierMath**: not our axis and not reachable without a model. Forfeit
  them explicitly and keep spending $0.

### 6.5 Where a win is already real and should be pushed, not re-litigated

Dependency memory at 1.000 vs 0.03/0.01 is the only axis where the published frontier is near
zero and we have a working mechanism. The fastest real route to making it undeniable is to run
the **published MEME episodes** (100 controlled episodes) through our store with our own oracle,
and to publish the store-vs-empty ablation on those same episodes. Self-built instances at
1.000 already exist; the published set is what would make the win transfer.

---

## 7. What this document does not claim

- It does not claim any capability, ownership, benchmark, acceptance, or terminal credit. Every
  row is `MEASURED_SANDBOX` / `authority: NONE`.
- It does not claim the 11/11 true-capability results mean general document or software
  capability. They are narrow typed capabilities with declared scope limits.
- It does not claim the 76.92 % blind-repair number is comparable to 99.4 %. Different task
  pools, different harnesses, self-chosen tasks, 20 graded vs 642.
- It does not claim the fix is a capability gain. Two more corpus sentences execute and one
  binding class is corrected; no registry row was promoted and no ledger row changed.
- It does not treat the 756 open PRs, the 759 branch-only entries, or the 6,449 modules as
  capability. Measured capability is the 11 specs, the 18 receipt-certified rows, and the
  numbers in §2 — nothing else.

**Files:** receipts `measure_20261130/fullN/receipts/`, logs `measure_20261130/logs/`,
raw JSON in `measure_20261130/`.
