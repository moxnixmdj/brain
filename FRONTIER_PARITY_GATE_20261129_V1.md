# Frontier Parity Gate — 2026-11-29

Authority: NONE. Sandbox measurement + public web sources. No capability is registered
and no family flips. Branch `arena/d699e0f9-brain` from `7121e93c`.

## 1. What was measured today (this sandbox, one runtime)

| Item | Result | Status |
|---|---|---|
| 11 true-capability specs (`execution_guard/true_capability_harness_v1.py run`, 500 instances each, OS_URANDOM seeds) | 11/11 PASS, 500/500 each | RE-RUN TODAY |
| MEME dependency memory (`canonical/evaluation/meme_protocol_bench_v1.py`, needs `PYTHONPATH=.`) | 36/36 (1.000) vs flat 12/36 (0.333) | RE-RUN TODAY |
| Single-experience learning loop (`canonical/tools/the_gap_closes_the_loop_v1.py`) | `all_claims_hold: false`; 0 rules stored | RE-RUN TODAY — FAILS |
| Real repo fixtures (`test_historical_repair_transfer_v1`, `test_quixbugs_repair_solver_v1`) | 7 errors/failures: `pytest` missing, QuixBugs dataset (`--quixbugs-dir`) not on disk | RE-RUN TODAY — NOT RUNNABLE HERE |
| `canonical/runtime/instant_learning_unified_spine_v1.py` | File does not exist on this branch or any branch in `git log --all` | ABSENT |
| SWE-bench Pro V2 HARD-51 (causal) | 0/51 in committed receipt | READ FROM RECEIPT, NOT RE-RUN (needs Docker/Harbor VM) |

Side effect of the gap-loop run: it overwrote `canonical/verification/THE_GAP_CLOSES_THE_LOOP_20261124_V1.json`
and `canonical/astra_runtime/state/ASSOCIATIVE_MEMORY_V1.json`. Both were restored with `git checkout --`.
The committed receipt still says `all_claims_hold: true`; today's run says `false`. Do not quote the committed
receipt as current.

## 2. Frontier baseline (public, Nov 2026)

- SWE-bench Pro V2 full: Claude Opus 5 99.4%; HARD-51 snapshot: Opus 5 98.0% (sources: llmlearner.com, benchlm.ai — board dates 2026-11-05/06).
- Terminal-Bench 4.1: Copilot Fusion 71.2% ±2.9 (tbench.ai mirror, snorkel.ai, 2026-11-19).
- GPQA Diamond 96.0%, FrontierMath T4 v2 97.6%, ARC-AGI-2 95.0%, ARC-AGI-3 62.7% standard harness (ARC Prize verified; vendor 99.9% is an adapter harness).

Vendor numbers are not independently reproduced. Harness changes move the same model by 10–20 points (MarkTechPost, Particula, Capital&Compute sources).

## 3. The gate (Law of total probability, applied per capability)

For a plan P on a real benchmark distribution D:

    P_real(pass) = C × R × S

- C = P(task in grammar/capability G | x ~ D)      coverage on the REAL distribution, not our probe set
- R = P(found within budget | x in G)              reachability inside the time budget
- S = P(sound | found)                              verifier soundness

Frontier parity requires P_real(pass) ≥ frontier score on the same D. Our own templates contributed C≈1 only on our
own probes. The 0/10 out-of-family result from the earlier audit is the measured cost of ignoring C.

Measured inputs today:
- S: high where a verifier exists (11/11 oracles; 500/500 each). Upper bound only.
- R: the gap loop shows R≈0 for single-experience learning (no rule stored).
- C on SWE-bench Pro HARD-51: 0 of 51 causal under the committed receipt (C×R = 0).

Gate result per plan (inputs cited above; no assumed numbers):

| Plan | C | R | S | P_real | vs frontier | Gate |
|---|---|---|---|---|---|---|
| A. Route existing 11 true capabilities to tasks | ≈0 on SWE/TB/GPQA (domain is docx/xlsx/SACCR/Pareto/etc.) | n/a | 1 | ≈0 | 98 pts below | FAIL |
| B. Fix gap loop, then instant learning | unmeasured (no 2nd-task distribution) | 0 today | 1 | 0 today | — | FAIL |
| C. Seed skill store from pre-base git history + re-run HARD-51 | unknown until run | unknown | unknown | unknown | — | UNMEASURABLE HERE (needs VM) |
| D. Zero-model bottom-up observational-equivalence synthesizer (COGS-style, cited below) | unmeasured on repo tasks | unmeasured | verifier-based | unknown | — | UNMEASURED |
| E. Fail-closed abstention + refusal-as-data | high on claimed set, low overall | — | 1 | ≤ coverage | below frontier on unconditional score | FAIL as parity claim; PASS as honesty property |

Conclusion: no plan passes the gate on a real benchmark distribution with evidence available today.
The binding term is C on real tasks, and the only real measurement (HARD-51) gives 0. The fastest honest move is
to measure C on the real 51 with the existing Harbor/Docker path before choosing among C and D.

## 4. Elon loop applied (Question → Delete → Simplify → Accelerate → Automate)

1. Question: which functions does a "model" provide, and what is the cheapest no-model route to each?
   - Code repair: localize via failing tests, then enumerate small edits, verify by test run. Route: bottom-up synthesis with observational equivalence (D).
   - Exact math: closed-form solvers + oracles (already 11 true caps).
   - Document edits: DOCX/XLSX kernels with package-integrity oracles (already measured).
   - Memory: deterministic dependency store (MEME 36/36 today).
   - Instant learning from one episode: rule store + replay admission (currently FAILS; B).
   - Computer use: AX/CDP tree + CLI routing (HCU, arXiv 2610.41432, reports best OSWorld 2.0 partial/binary — no-model route is structural observation, not pixels). Not built here.
   - Open-domain knowledge (GPQA/FrontierMath): requires external knowledge; zero-model route is JIT retrieval over a local corpus. No corpus in repo to measure; not built.
2. Delete: remove the 0-coverage claims from the plan list (spine file that does not exist; "wired organs" counted as coverage).
3. Simplify: one router, one verifier contract, one receipt format. Plan D replaces per-task if/elif templates with a grammar + observational equivalence.
4. Accelerate: fastest measurable step = run the existing 4 real upstream repair fixtures (boltons, more-itertools) with pytest installed, and measure C on them. Cost: no model, no VM.
5. Automate: put the gate computation in a script that reads receipts and refuses to print a parity claim when any factor is unmeasured.

## 5. External techniques (from web search, 2026; cited for direction, not for numbers)

- JitRL — non-parametric experience memory with closed-form logit correction, training-free [1](https://arxiv.org/html/2601.18510). Needs an LLM; relevant only if we use one.
- JitMem (Salesforce) — store raw trajectories, decide extraction at task time; reports +16.2 ALFWorld, +16.3 WebShop vs strongest baseline [2](https://supergok.com/just-in-time-memory-ai-agents/). Vendor-reported; LLM-based.
- JAM — query-conditioned runtime memory construction [3](https://arxiv.org/abs/2609.34385v1).
- COGS — counterexample-guided observational e-graph synthesis, reported to outperform cvc5 on LIA SyGuS benchmarks [4](https://repositum.tuwien.at/bitstream/20.500.12708/230505/1/frankel-2026-Synthesis%20with%20Counterexample%20Guided%20Observational%20Equivalen...-vor.pdf). Zero-model. Benchmarks are SyGuS, not repo repair — C is unmeasured for our tasks.
- Hybrid Computer Use — unified programmatic + AX + GUI channels; highest OSWorld 2.0 partial/binary among compared systems [5](https://arxiv.org/abs/2610.41432).
- SWE scaffold effect — same weights swing 67.8%→90.0% on SWE-bench Verified with harness alone [6](https://capitalandcompute.net/blog/why-local-llms-fail-agentic-coding/). Implies harness is part of the measured system.

## 6. Next measurable actions (ordered; each has a receipt)

1. Install pytest in a venv; run the 4 real upstream repair fixtures; record C on them. (no model, no VM)
2. Obtain QuixBugs dataset via the existing tool path, re-run `test_quixbugs_repair_solver_v1` with `--quixbugs-dir`. Record C and R.
3. Repair the gap loop so learn stores a rule and recall needs no scan; re-run; only then update its claim.
4. With explicit approval for a disposable VM (cost is not $0): run HARD-51 with seeded store vs empty store, the same 51 tasks, official harness. Only then fill C×R for SWE.
5. Re-run the gate script; change the plan until P_real ≥ frontier on the same D — or report FAIL.

## 7. Known gaps / honesty notes

- Spine file (`instant_learning_unified_spine_v1.py`) does not exist in this repo; any prior claim of it is withdrawn until a file and receipt exist.
- Frontier numbers are vendor or board-reported; not reproduced here.
- No plan in §3 passes the gate today. This document does not claim parity.
