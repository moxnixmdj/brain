# PHASE 13 — The Smartest Path, Measured (2026-12-03)

Authority: NONE — producer-run sandbox measurement. Every number below was measured
**today, on this commit** (`git rev-parse HEAD` stamped inside
`FRESH_THREE_FACTOR_REMEASUREMENT_20261203_V1.json`). Reproduce with:

```
.venv/bin/python fresh_three_factor_remeasurement_20261203.py          # 21 s, $0.00, 0 model calls
.venv/bin/python -m pytest canonical/tests/test_historical_repair_transfer_v1.py \
    canonical/tests/test_retained_repair_production_qualification_v1.py \
    canonical/tests/test_retained_repair_boundary_v1.py -q             # 255 s
```

No stale receipt is cited anywhere in this document. Numbers from Nov 11–13
(`0/51`, `5/231`, `5/40`, `23.59%`) are quarantined as stale-by-policy unless
re-run against current code.

---

## 0. Why we were slow (measured, not felt)

1. **We validated against ourselves.** Phase 11's gate computed `P(pass | x ∈ template
   family)` and compared it to frontier *unconditional* scores. `P(x ∈ F) ≈ 1` held only
   because the probe matched the templates. Outside: `0/10`. The fix is structural (3-factor
   gate, §4), not disciplinary.
2. **We optimized a metric that gates nothing.** Iter-4's `90.89%` SWE math *depended on*
   E-Stitch depth-collapse `k ≥ 3.5`. Measured today on real data: the compressor merges
   **0 of 151 rules** learned from 328 real upstream commits (`compression_ratio = 1.0`),
   and cProfile shows rule *matching* is NOT the bottleneck — `_instantiate_template`
   (deepcopy + AST transform per match) is **83% of `apply_to_expr` wall time**. The k≥3.5
   requirement was aimed at the wrong factor. Deleted (§2).
3. **Stale receipts were treated as current.** Policy now: a receipt whose stamped
   `git_commit` differs from the code under test is stale and may not be cited.
4. **174 organs exist; the fast front door was only partially wired.** `DarkCapabilityRegistry`
   now probes **174/174 importable** (165/165 stdlib-only) in ~1.2 s once numpy/lark/pillow/sympy
   are present. Importable ≠ wired ≠ coverage — so wiring is only counted when a measurement
   moves (§4).

---

## 1. What was measured today (fresh, on-disk, non-circular)

| # | Measurement | Result | Source of truth |
|---|---|---|---|
| M1 | Dark-engine catalog probe | **174/174 importable**, 165/165 stdlib-verified, ~1.2 s | `probe_all()` live |
| M2 | Instant replay, 4 REAL upstream fixes (boltons/more-itertools, on disk) | **2/4** yield expression rules from ONE showing; the 2 zero-guard fixes are statement-level → 0 expression rules | `learn_from_file_pair` + replay probe |
| M3 | Real git-history instant learning (full clones, 328 commits) | 165+163 commits → 69 pairs → **151 rules, 0 model calls**, 2.4–13.4 s; E-Stitch merged **0** | `learn_from_repo_history` |
| M4 | Futamura compile-away front door | call 1 (search+verify+compile): **0.099 ms** → `INSTANT_LEARNED_AND_COMPILED_TO_RUNG0`; calls 2–3: **0.016 ms** `RUNG0_COMPILED_WORKFLOW` (6× faster, 0 search, 0 model) | `solve_or_instant_learn` live |
| M5 | MEME protocol bench | dependency memory **36/36 (1.000)**, false-success claims **0**, ~5 ms; flat retrieval **12/36 (0.333)** with 6 false successes; self-check separates honest/liar/stub | `meme_protocol_bench_v1` live |
| M6 | Repair curriculum, fresh pytest on this commit | **67 passed + 16 subtests, 0 failed, 255 s** — includes zero-search warm repair (`repair_search_invocations == 0`), **hidden held-out audit pass**, cross-process persistence, safe degradation to search when memory is deleted, and correct REFUSAL to learn an unsafe rename (`FAILED_MUTATED_TWIN_VERIFICATION`) | 3 curriculum test files |
| M7 | Rule-replay hot path | ~10–30 ms/site at 151 rules (warmth-dependent); profile: 83% instantiation | cProfile + latency probe |
| M8 | Memoization experiment (rejected) | byte-identical outputs (8,880/8,880 rewrites), 29.8 → 21.3 ms/site (1.4×) at ~20% cache-hit rate → **REJECTED and reverted** (fails best-part-is-no-part) | controlled A/B, same conditions |

M6 is the headline: **instant learning (learn once → replay forever, zero search) works
end-to-end on real upstream-derived code, verified by held-out audits, persistent across
processes, degrading safely to search, and refusing to learn unsafe rules.** The mechanism
is not the gap. Coverage breadth is (M2).

---

## 2. Elon's 5-step loop

### QUESTION — what is the real bottleneck? (answered by measurement, not assumption)
- Repair domain: **coverage of the instant grammar at statement level** (M2: 2/4), not search
  (cold search repairs everything the curriculum tests), not verification (audit-separated, M6).
- Speed domain: **instantiation cost per match** (M7), not rule count (M3: merging 0 rules
  changes nothing about latency).
- Computer-use domain: **hidden-state recovery** — the #1 published failure mode of OSWorld-V2
  (39.8% multi-item state tracking; recovery/maintenance of hidden state named the single most
  damaging failure). We own an oracle-judged dependency memory that passes deletion/cascade/
  absence at 36/36 in 5 ms (M5) and it is not yet the state layer of the world-model organs.

### DELETE
1. **The `k ≥ 3.5` depth-collapse gate requirement** — measured 0 merges on real data; it
   gated nothing (matching/instantiation is the real cost). Kept: the compressor itself
   (opportunistic dedupe, costs nothing). *A metric that cannot move when the system improves
   is decoration.*
2. **The rejected memoization patch** (M8) — reverted; the experiment's numbers are kept in
   the receipt so nobody re-runs it blindly.
3. **Stale Nov receipts as citable evidence** — quarantined by the commit-stamp policy.
4. **Import-count as wiring proof** — a organ counts as wired only when a named measurement
   moves (this is exactly the Phase-11 mistake #4; now enforced by the gate's receipt format).

### SIMPLIFY
One front door already exists and is measured fast: `solve_or_instant_learn` (Rung-0 compiled
replay → search on miss → Futamura-compile the first verified win) plus the retained-learning
repair pipeline (`crystallize_code_fix` → zero-search replay). The simplification is
**policy, not code**: every capability claim must name which of M1–M8-style measurements it
moves. No new engine is added until an existing measurement shows the missing factor.

### ACCELERATE (measured + planned, each with its verification)
- Already at frontier-beating latency where measurable: Rung-0 replay **0.016 ms** (frontier
  agent loops run seconds per step and scale by *more* turns: SWE-Dev needed 45 interaction
  turns to gain 2.6 points).
- Planned part A1: **caller-side lazy top-K instantiation** — additive parameter on
  `apply_to_expr`/`propose_source_rewrites` (default = current behavior), so callers that only
  splice the best few rewrites stop materializing all ~74/site. Expected: 3–10× on the
  instantiation-dominated path. Verification: byte-equivalence harness for the default path +
  M7 latency probe + the 15 subtree/E-Stitch tests (currently green, 13.7 s).
- Planned part A2: **statement-level instant-learning deltas** — generalize the existing
  delta extractor to guard-insertion patterns via the same alpha-normalized rule machinery
  (no new engine, no task-specific branch: the rule form is `guard(cond) → early-return`,
  learned from real diffs, e-class-merged). Expected: M2 coverage 2/4 → 4/4 on disk.
  Verification: the same replay probe + curriculum pytest stays 67+ green.

### AUTOMATE
- Every verified repair already auto-crystallizes (M6 warm arm). Extend the same policy:
  **every green run of this probe re-stamps the receipt with the current commit** — old
  numbers self-quarantine.
- The 3-factor gate (§4) is the only admissible pre-action math; it is executable
  (`fresh_three_factor_remeasurement_20261203.py`), not a document.

---

## 3. Frontier reference points (researched today)

| Domain | Frontier today | Our fresh measured position |
|---|---|---|
| SWE-bench Verified | closed frontier ~65–75%; best open 32B: SWE-Dev **36.6%** via iteration scaling (45 turns), SWE-Reasoner **46%** via PRM/ORM beam + repro-code verification ([arxiv 2506.07636](https://arxiv.org/pdf/2506.07636), [alphaxiv 2503.23803](https://www.alphaxiv.org/abs/2503.23803)) | mechanism parity+: zero-search replay 0.016 ms + audit-separated verification + refusal. **Distribution parity NOT claimable here** (no Docker repos on disk; claiming it would repeat Phase-11) |
| Continual learning / agent memory | task-specific family memory + execution-tested acceptance: 0.713→0.816 ([arxiv 2609.29144](https://globalresearchspace.com/space?star=https%3A%2F%2Farxiv.org%2Fabs%2F2609.29144)); meta-learned memory designs ([ALMA, arxiv 2602.07755](https://arxiv.org/abs/2602.07755)); sparse memory layers cut forgetting 71–89%→11% ([jessylin.com](https://jessylin.com/2025/10/20/continual-learning/)) | we already run task-family routed, execution-verified memory (`RoutedContinualMemory` + `VerifiedSkillStore`); MEME dependency memory **36/36 vs flat-retrieval 12/36** on an oracle-judged instrument with liar/stub controls |
| Computer use | OSWorld ~34.5–38.1% (Agent S2 / OpenAI CUA); **OSWorld-V2: best agent 7.8% binary**, avg 318 tool calls, hidden-state recovery the #1 killer ([o-mega survey](https://o-mega.ai/articles/the-2025-2026-guide-to-ai-computer-use-benchmarks-and-top-ai-agents), [OpenAI CUA](https://openai.com/index/computer-using-agent/), [OSWorld-V2](https://wp2025.cs.hku.hk/fyp25014/)) | organs importable (174/174); dependency memory targets exactly the #1 failure mode; **no live environment in this sandbox → no claim** |
| ARC / novel reasoning | ARC-AGI-2: best ~3%, no leading model >5% (May 2025); humans ~100% in ~2.3 min; walls = in-context symbol definition + multi-rule interaction ([arxiv 2505.11831](https://arxiv.org/pdf/2505.11831), [arcprize.org](https://arcprize.org/blog/arc-agi-2-technical-report)) | frontier here is *low* — a symbolic instant-learning system with e-class generalization is the right shape to beat it; needs raw-frame, no-oracle harness → blocked in sandbox, **no claim** |
| Program synthesis / e-graphs | equality saturation still active frontier PL research (Dec 2026: ES as abstract interpretation, versioned e-graphs, [arxiv 2612.00698](https://arxiv.org/abs/2612.00698)) | our E-Stitch is a narrow 4-rewrite e-class; measured merge rate 0 on real data → compress-at-scale is a research question, not a gate requirement |

---

## 4. The pre-action math gate (executable, 3-factor, non-circular)

```
P_real(pass) = P(x ∈ G)  ×  P(found | x ∈ G, T_max)  ×  P(sound | found)
               coverage      reachability               held-out soundness
```

Measured per domain (fresh numbers only):

| Domain | F1 coverage | F2 reach (budget) | F3 soundness | P_real | Verdict |
|---|---|---|---|---|---|
| Python repair — instant path, on-disk families | 4/7 learnable-without-search ≈ **0.57** (M2+M6; `integer_encoding` correctly refuses) | **1.0** — everything not instantly learned is repaired by bounded search in-budget (M6 cold arms) | **1.0** — hidden audits + upstream tests held out (M6) | instant **0.57**; repaired-with-audit **1.0** on the 10 on-disk tasks | PASS on disk; **meaningless vs frontier distribution** (P(x∈F)≈1 by self-selection — the Phase-11 trap, now named and refused) |
| Memory / continual | **1.0** (6/6 ops × 6 instances, M5) | **1.0** (~5 ms) | **1.0** (oracle recomputes; liar/stub controls separate) | **1.0** on instrument | AHEAD of the instrument's own flat-retrieval baseline (0.333) and of the published interference problem the 2609.29144 paper had to fix by architecture |
| SWE-bench Verified distribution | unknown | unknown | unknown | **not claimable in sandbox** | blocked on external environments, not on plan quality |
| OSWorld / ARC | unknown | unknown | unknown | **not claimable in sandbox** | same |

**The gate's standing rule:** any plan action must show, before code, which factor it moves
and by how much, and after code, a re-run of this probe proving it. If the product does not
meet the target, the plan is redesigned — *or the target is declared unmeasurable here and
the action is re-scoped to what is*. Claiming parity we cannot measure is the exact failure
mode this gate exists to prevent.

---

## 5. Ranked actions (math per action, minimal parts)

| # | Action | Parts | Expected Δ (measured target) | Verification | Status |
|---|---|---|---|---|---|
| A1 | Lazy top-K instantiation on `apply_to_expr` callers | 0 new engines, additive param | M7: 10–30 → <5 ms/site | byte-equivalence (default path) + 15 tests + latency probe | next |
| A2 | Statement-level instant deltas (guard-insertion rule form) | 0 new engines | M2: 2/4 → 4/4 on-disk instant coverage | replay probe + curriculum 67+ green | next |
| A3 | DependencyMemory as state layer for world-model/computer-use organs | wiring only | targets OSWorld-V2 #1 failure mode (hidden state) | MEME 36/36 stays + synthetic multi-object workflow traces | next |
| A4 | Freshness gate automation (commit-stamped receipts, probe as pre-PR gate) | 0 (probe exists) | stale-data failure mode → impossible | receipt diff shows commit stamp | DONE (this turn) |
| A5 | Scale rule library (clone more upstream repos; measure merge rate + latency at 10³ rules) | 0 | decides *with data* whether a compression index is ever worth a part | M3/M7 re-run at scale | queued |
| A6 | External environment bridges (SWE-bench Verified subset, OSWorld-V2 tasks, ARC-AGI-2 raw frames) | environment work | the only path to *distribution* parity claims | real runs, fresh receipts | blocked in sandbox |

Sequencing logic: A1/A2 move measured factors on data we already have; A3 moves the factor
the published frontier says matters most for computer use; A5 refuses to build a compression
index until the scale data proves it pays; A6 is where parity claims become legal — and
until then this document claims **no** frontier-distribution parity, because the math gate
forbids it.

## 6. The instant-learning breakthrough (the underused massive capability)

M4+M6+M3 together are already a system nobody at the frontier runs: **experience → rule in
one showing → 0.016 ms replay forever → auto-refusal when unsafe → auto-fallback to search**.
The frontier's own papers are converging on the same shape from the weight side (test-time
iteration scaling, execution-verified skill memory). The unusual plays it unlocks, in order:

1. **Deploy-and-learn with zero labeling:** drop the runtime into any repo, run
   `learn_from_repo_history` (M3: 328 commits → 151 rules in seconds, $0.00) — every repo
   teaches its own repair grammar before task #1.
2. **Compile-away everything verified (Futamura):** first verified win becomes Rung-0
   microseconds thereafter (M4) — the 45-turn iteration-scaling arms race becomes irrelevant
   for learned families.
3. **Hidden-state memory as the computer-use moat:** OSWorld-V2's authors name hidden-state
   recovery the single most damaging failure; our dependency memory answers deletion/cascade/
   absence at 36/36 in 5 ms with oracle-judged ground truth (M5) — wire it (A3) and the
   frontier's #1 weakness is our strongest organ.
4. **Refusal as a feature, measured:** `FAILED_MUTATED_TWIN_VERIFICATION` (M6) shows the
   system declining to learn an unsafe rule — frontier agent memory literature reports
   "harmful acceptance" as the failure mode; we fail closed and it is now in a fresh receipt.

---

*Producer: arena agent, 2026-12-03. All measurements reproducible from the two commands at
the top. No benchmark number in this document is older than today.*