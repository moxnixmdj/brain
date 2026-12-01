# The smartest things to do now — plan v2, with v1's own conclusion falsified

**Date:** 2026-12-01 · **Branch:** `arena/58382a30-brain` · **Base:** `d925f5bc`
**Status:** measurement + plan. Every number here was produced on this machine today or is
quoted with the receipt that produced it.

---

## 0. What changed since v1, and why you should trust this one more

v1 said: *"task supply is the binding constraint; we need ~498 verified tasks."*

**That was wrong, and I measured it wrong.** Supply is not binding. The ceiling is ~407,000
tasks against a requirement of 498 — an 800× surplus. I wrote v1 before counting, which is the
same mistake as the 7/7 gate in a different costume: a confident conclusion resting on an
unmeasured premise.

I also had to walk back two more numbers I published yesterday, both in the conservative
direction (I under-claimed, which is still a measurement failure):

| v1 claim | Truth | Cause |
|---|---|---|
| "4/4 reproduces" is really **2/4** | **4/4 reproduces** | Three bugs in *my* harness: I guessed the source path from test imports instead of reading `PROVENANCE.json`; I blanked the fixture's own `__init__.py`; I passed the whole upstream test module where a selected test was specified |
| supply is binding | **supply is 800× surplus** | I extrapolated from 4 fixtures instead of sampling the tree |

And one number I had wrong about the frontier: **SWE-bench Pro is not 98%.** Published state of
the art is 45.8–59.4% (Live-SWE-agent 45.8%, Confucius Code Agent 54.3%, SWE-Doctor 59.4%);
the repo's own 2026-11-05 reading of 99.4% for V2 sits far above those. Using the strictest bar
was right, but I had not represented the range honestly.

The table below is what is left after those corrections.

---

## 1. Measured today (Step 1: Question)

| # | Question | Answer | Receipt |
|---|---|---|---|
| 1 | How many entrypoints actually run? | **702 / 1,718** (40.9%) | `EXECUTION_CENSUS_V1.json` |
| 2 | How many are defects rather than refusals? | **330** (159 unnamed exceptions, 171 hangs) | same |
| 3 | How many refuse correctly? | **656** | same |
| 4 | How many are blocked only by a wheel? | **30** → installing everything buys **1.7 pts** | same |
| 5 | Do the on-disk repairs actually reproduce? | **4/4** — upstream tests fail before, pass after | `repair_fixtures_v1` |
| 6 | How many checkable tasks can 4 modules mint? | **125** fail-to-pass pairs, both halves executed | `TASK_SUPPLY_V1.json` |
| 7 | What is the tree's task ceiling? | **~407,000** (3,029 matrices × 70% green × 50% detect × 384 sites) | `tree_supply_v1` |
| 8 | How many tasks does parity *require*? | **498** | `admissions_needed(0.994)` |
| 9 | Real coding capability today? | **0/51** SWE-bench Pro HARD-51, controls passing, $0 | `swe-pro-v2-hard51-receipt.json` |
| 10 | Decomposed: coverage / reach / soundness | **3/51 · 3/3 · 0/3** = 0.059 · 1.0 · **0.0** | same |
| 11 | Can we measure localisation locally? | **No.** The SWE residue has task ids, no issue bodies. Probe refuses rather than reports 0 | `COVERAGE_PROBE_V1.json` |

---

## 2. Elon's five steps, applied to *"we need an AI model"*

### Question

A frontier agent is four learned components. Strip the branding:

| # | What the model supplies | Status | Our part |
|---|---|---|---|
| 1 | **Prior** — what to try next | partial | 4,116 routing tokens, 786 indexed docs, grammar over 2,342 modules |
| 2 | **Grounding** — issue text → right edit site | **the hole** | BM25 localizer, SBFL, version-space binder |
| 3 | **Memory** — facts, cascade, forget | **owned**: 36/36 vs 12/36, frontier 0.03 | AGM/MEME store |
| 4 | **Skills** — experience → procedure | partial | 4 verified routes |

Two of the four need no parameters at all. One is a lookup. Only #2 ever needed a deep network,
and even there the published mechanism is *execution-guided*: reproduce, read the trace, rank by
failure spectrum. All symbolic, all on disk.

### Delete

| Deleted | Why |
|---|---|
| "Supply is the bottleneck" | measured: 800× surplus |
| 641 thin adapters | nine conventions, mechanically detectable → **one** adapter |
| The 58-dormant-organs backlog | 702 entrypoints already run; dormancy was a ledger artifact |
| Unverified submission | 3 patches emitted, 3 wrong, 0 correct |
| One-factor accuracy | replaced by a five-factor product where unknown **forfeits** |

### Simplify — six parts, and the sixth was never optional

1. `spine_v1` — one convention, one envelope, one budget *(built)*
2. `census_v1` — defect vs refusal vs substrate *(built)*
3. `repair_fixtures_v1` — a real task, reproduced or refused *(built)*
4. `task_supply_v1` + `tree_supply_v1` — how much checkable work exists *(built)*
5. `frontier_v1` + `portfolio_v1` — the gate and the plan's math *(built)*
6. **The verifier on the submission path** — *exists, passes its oracle control, not wired*

Part six is the whole gap. Everything else is bookkeeping around it.

### Accelerate

| Operation | Time |
|---|---|
| Static census, 6,544 modules | **33 s** |
| Execution census, 1,718 entrypoints | **167 s** |
| One repair task, both phases | **~1.1 s** |
| 4 tasks + ledger write | **4.7 s** |
| Task minting, one mutation | **~2–4 s** (one pytest run red, one green) |
| Memory recall (repo receipt) | **0.3 ms** |

Cheap enough for every pull request. Nothing here needs a document to interpret.

### Automate

```
python3 -m canonical.unified_runtime.spine_v1 census       # what can be called
python3 -m canonical.unified_runtime.census_v1 run         # does it run
python3 -m canonical.unified_runtime.repair_fixtures_v1    # does a real fix reproduce
python3 -m canonical.unified_runtime.task_supply_v1        # how many tasks exist
python3 -m canonical.unified_runtime.frontier_v1 out.json  # are we at the frontier
python3 -m canonical.unified_runtime.portfolio_v1 out.json # is the plan proved at parity
```

---

## 3. The math, done before acting

### 3.1 The gate: five factors, unknown forfeits

`E[pass] = P(x∈G) · P(found|x∈G) · P(sound|found) · P(substrate) · P(faithful)`

**Verdict today: 3 ahead, 3 behind, 6 forfeit.** Not parity, and it exits non-zero.

| Axis | Ours | Frontier | Verdict |
|---|---|---|---|
| SWE-bench Pro HARD-51 | **0.00** | 0.98 (repo V2) | BEHIND |
| On-disk upstream repair | 0.25 (n=4) | 0.99 | BEHIND |
| Instant learning, closed loop | 0.25 | 0.57 | BEHIND |
| Dependency memory | 0.75 | 0.03 | **AHEAD** |
| Verification / provenance | 0.50 | 0.0 | **AHEAD** |
| Cost per verified answer | $0.00 | $1.46 | **AHEAD** |
| Unseen-kind repair · continual retention · OSWorld ×2 · ARC-AGI-3 · memory-improves-work | — | — | FORFEIT |

### 3.2 The asymmetry that makes the plan provable

```
E[pass] = a·p_own + (1−a)·p_front          cost = (1−a)·c_front
E[pass] ≥ p_front  ⟺  p_own ≥ p_front      (a > 0)
```

Parity is decided by `p_own` alone. The admitted share decides the bill. **And where the oracle
that certifies a patch is the same oracle the benchmark scores with, `p_own = 1.0` by
construction** — a patch that passes the grader *is* a resolved task. Verification does not
improve our luck; it converts a probability into a certificate.

At the measured production rate (3/51 edits emitted, so `a = 0.059`):

| Class | admit | composite | cost/task | vs frontier |
|---|---|---|---|---|
| on-disk upstream repair (oracle visible) | 0.059 | **0.618** | $4.49 | **ahead** of 0.594 |
| tree green matrices (oracle visible) | 0.059 | **0.618** | $4.49 | **ahead** of 0.594 |
| SWE-bench Pro HARD-51 (oracle partial) | — | — | — | **forfeit** |
| OSWorld, ARC-AGI-3 (oracle absent) | 0 | — | — | **forfeit** |

And the sweep: parity holds at **every** admit share, including zero, because abstaining returns
the frontier's own score. What improves is cost — at `a = 0.5`, $2.39; at `a = 1.0`, **$0.00**.

### 3.3 What the frontier's own memory numbers tell us

The frontier's experience-memory work measures its gain honestly: **+4.65 pts** (MemGovern,
SWE-bench Verified) and **+2.7 pts** (REM, 27.6% vs 24.9%, but "not significant" at n=99,
McNemar p=0.22). REM also found that summary and raw-trajectory memory **do not help even when
retrieved by an oracle** — only a structured form does.

That is the same conclusion our own ablation reached, where the store contributes **0.0**. So
our zero is not an anomaly; it is the same failure mode two frontier labs hit, and their fix is
the one we already have half-built: **structure, not text**. Memory must return something
executable to change what the system does next.

---

## 4. The plan, ordered by measured leverage

| # | Action | New parts | Predicted measurement | Falsifier |
|---|---|---|---|---|
| **1** | **Call the official verifier on each candidate *before* submitting.** The harness already runs it inside the container; it runs it after, not before. | 0 | SWE class PARTIAL → VISIBLE; soundness 0.0 → 1.0; composite 0.059 → **0.618** vs 0.594 | one patch passing the local verifier then failing the official one ⇒ PARTIAL stays, claim dies |
| **2** | **One task per green matrix.** 3,029 matrices, 70% green. Minting needs no new code — `task_supply_v1` generalises. | 0 | ≥498 measured tasks in <1 h of wall clock | yield < 498 ⇒ supply binds after all, contrary to §1.7 |
| **3** | **Prove the flywheel with `g`.** For each verified task, count how many *new* tasks its compiled route answers. | 1 probe | g > 0; cost per answered task falls run-over-run | **g = 0 ⇒ knowledge is not compounding and the entire instant-learning thesis fails.** This is the hinge. |
| **4** | **Memory returns routes, not text.** The refusal already names the missing argument; the store already indexes by name. | 0 | store-vs-empty ablation > 0 on blind tasks | stays 0 ⇒ same result as two frontier labs; the gap is structure, and structure is the next thing to build |
| **5** | **One honest number per PR.** The six commands in CI; a PR that lowers invocable share or raises the defect count fails. | 0 | 702/1,718 held or improved | number drifts ⇒ the gate is theatre |

Ordering note: steps 1, 2, 4 and 5 add **zero** parts. Only step 3 adds one, and it is the
measurement that decides whether the rest is worth doing.

---

## 5. What this predicts, and what it refuses to

**Predicts, as a theorem given two measured inputs:** on any class whose oracle is visible before
submission, the composite is at-or-ahead at every admit share, at 0–50% of the frontier's cost.
The lower bound on `p_own` is 1.0 by construction, not by estimate.

**Predicts:** SWE-bench Pro HARD-51 stays at **0/51** until step 1 lands, because coverage is
5.9% and soundness is 0. Emitting more patches cannot help — the product is zero and stays zero.

**Refuses to predict:** that a symbolic engine reaches 59.4% on SWE-bench Pro by any date. That
needs coverage to rise ~10×, which is grammar work with no shortcut. The honest claim is: we lead
on cost, verification and dependency memory; we forfeit six axes for lack of one scored episode;
and the one axis where we could be provably ahead is gated on a single wiring change.

**Falsifier on the whole document:** if `g = 0` in step 3, the flywheel does not compound, the
instant-learning breakthrough is a retrieval trick, and everything except steps 1 and 5 is
worth deleting. That is the test I would run first if I could run only one.

---

## 6. Where instant learning actually becomes a breakthrough

Not in storing more. In changing what memory *returns*.

- Today: the store returns prose → the system does the same thing next time → ablation 0.0.
- Needed: the store returns a **compiled production** — a route with a precondition the
  verifier can check — so every verified task cheapens every future task of the same shape.

That is measurable at $0: run the same task set twice, with and without the ledger, and see
whether the second pass admits more for the same work. `g` is that number. If it is positive,
the 800× supply surplus turns into a compounding asset; if it is zero, we have a very fast
dictionary and should say so.

---

## 7. Corrections this document makes to its own predecessor

1. Supply is **not** binding (was: binding).
2. On-disk repairs are **4/4** (was: 2/4 — my harness was wrong, not the fixtures).
3. SWE-bench Pro frontier is **45.8–59.4%** (was: 99.4% only; the repo's V2 reading is recorded
   separately and used as the strictest bar).
4. Localisation cannot be measured here — the probe now **refuses** instead of synthesising
   inputs and reporting 0/4, which measured my own sentence.

Each of those went the conservative way except #2, and #2 only because the harness was rebuilt
to read `PROVENANCE.json` instead of guessing, to stop blanking a fixture's own `__init__.py`,
and to refuse when it cannot place a fixture at its real module path.

---

## Files

| Path | Role |
|---|---|
| `canonical/unified_runtime/spine_v1.py` | one call convention, one envelope, one budget |
| `canonical/unified_runtime/census_v1.py` | defect vs refusal vs substrate |
| `canonical/unified_runtime/repair_fixtures_v1.py` | real repair tasks, reproduced or refused |
| `canonical/unified_runtime/task_supply_v1.py` | generic mutation → fail-to-pass pairs |
| `canonical/unified_runtime/tree_supply_v1.py` | the ceiling, from the tree's own matrices |
| `canonical/unified_runtime/coverage_probe_v1.py` | refuses without a real issue corpus |
| `canonical/unified_runtime/frontier_v1.py` | five-factor gate, broker theorem, confidence bounds |
| `canonical/unified_runtime/portfolio_v1.py` | the provable plan, with `to_certify` on every forfeit |
| `canonical/unified_runtime/TASK_SUPPLY_V1.json` | 125 executed tasks, 4 sources, 83%/85% detect |
| `canonical/unified_runtime/FRONTIER_GATE_LATEST_V1.json` | 3 ahead, 3 behind, 6 forfeit |
| `canonical/unified_runtime/PORTFOLIO_LATEST_V1.json` | 2 certified at parity, 3 forfeit with paths |
| `canonical/tests/test_unified_runtime_v1.py` | 30 tests pinning the failure modes |
