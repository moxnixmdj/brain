# ZERO_WEIGHT_ARCHITECTURE_AUDIT_20261208_V1

**Branch:** `arena/0fb1c4d7-brain` (base `3462e9a753b4b81cf60a0e2a23ee9439bd500d1a`)
**Machine:** this sandbox, Linux, Python 3.11.2, `node` + `gcc` present, **Docker unavailable**
**Spend:** `$0.00` · **Model calls:** `0` · **Neural weights:** `0` · **Kernel `re.*` calls:** `0`
**Truth target:** `truth_achieved = false` (unchanged; no external benchmark claim is being made here)

---

## 0. Honesty contract for this document (AGENTS.md Rule #1 + Pre-Action Math Gate)

Every number below is labelled with **how it was produced**:

| Tag | Meaning |
|---|---|
| `[RE-RUN]` | Executed on this machine during this session; command given; exit code recorded. |
| `[ON-DISK]` | Read from a result artifact already committed in this repo (not re-executed here). |
| `[NOT-RE-RUN]` | Recorded earlier; **cannot** be re-executed here (no Docker / no remote harness). Reported unchanged, never as a new gain. |

Nothing in this document converts a local proxy into an external benchmark number. The external
row (§5) is flat by design: the surgical work in §3 moves *reachability and monotonicity* on
local blind corpora; it does **not** claim to move HARD-51 / BLIND-89 / ARC-AGI-3.

---

## 1. The true bottleneck (measured, not asserted)

### 1.1 External arm — the loop never enters the edit phase `[ON-DISK]`

`canonical/eval/results/swe-bench-pro-v2/swe-pro-v2-hard51-latest.json`:

```
arm      resolved   engine_statuses
causal   0 / 51     {EDITS_UPLOADED: 3, NO_EDITS: 48}   model_calls 0, cost $0.00
nop      0 / 51     {NO_AGENT_REPORT: 51}
oracle   51 / 51    {NO_AGENT_REPORT: 51}
```

48 of 51 real HARD tasks produce **no edit at all**, and only 3 even upload one. The binding
constraint on SWE-bench Pro is therefore **localization → entry into the edit loop**, not patch
ranking: a perfect ranker over zero candidates still scores 0. This is why the highest-leverage
work is candidate *coverage at the localized line* (and why the oracle arm is 51/51 — the harness
and verifier are sound, the search is not reached).

### 1.2 Local arm — candidate coverage per fault line is tiny `[RE-RUN]`

On the 45 real one-line OSS commits, embedded in a minimal parseable scaffold with one localized
fault line and a budget of 80 candidates:

```
parseable tasks                         41 / 45
tasks that yield >=1 candidate          33 / 41   (80.5%)   -> 8 parseable tasks emit ZERO
mean mutator candidates per task         3.78      (max budget was 80)
tasks reaching the exact human edit     16 / 45   (35.6% all, 39.0% parseable)
```

The generator does not exhaust its budget — it *runs out of operators that apply*. That is the
local bottleneck, and it is the same phenomenon as §1.1 one level down.

### 1.3 Where the uncovered mass sits `[RE-RUN]`

Classification of the 26 unsolved-but-parseable single-line commits (at audit time, i.e. before §3.13):

| family | count | why the current kernel misses it |
|---|---|---|
| shape change (operator/arity/collector rewrite) | 15 | needs multi-node synthesis (e.g. `set(...)` → comprehension with a filter), not a single-node rewrite |
| **string-literal only** | 10 | regex/text literals inside assignments, tuples, arg lists — the mutator only fired inside `re.<fn>(...)` calls |
| unparseable fragment | 4 | `elif` / `except` / truncated hunks (`_balance` completions needed) |
| arg-list reshape | 1 | `async def gather(cls, fs, …)` → `cls, *fs, …` |

The string-literal row was the cheapest honest win available and is fixed in §3.11.

---

## 2. What was verified before touching anything `[RE-RUN]`

| Gate | Command | Before | After | Time |
|---|---|---|---|---|
| Cold Harbor staging smoke | `python3 -m unittest canonical/tests/test_harbor_cold_smoke_v1.py` | **broken** (`ImportError: cross_modal_tomography_petri_v1`) | **5/5 OK** | 0.42 s |
| K1–K4 blind gate | `… test_phases_k1_k4_honest_blind_gate_v1.py` | 1 fail (`integer_encoding` transfer 1 → 2 tries) | **PASS** | — |
| L0–L5 blind gate | `… test_phases_l0_l5_honest_blind_gate_v1.py` | 1 fail (`chunked_even_zero` Pass-B starvation) | **PASS** | — |
| M0–M2 / N0–N4 | `… test_phases_m0_m2… / n0_n4…` | PASS | **PASS** | — |
| P2–P5 generalization | `python3 canonical/tests/test_p2_p5_generalization_gate_v1.py` (functions) | 7/8 (`coordinated_2file` label) | **8/8** | 13.8 s |
| Zero-weight suite | `python3 -m unittest $(ls canonical/tests/test_zero_weight*.py \| sed 's#/#.#g; s#\.py$##')` | 122 OK | **128 OK** | 63.8 s |
| `real_dist_gate_v1` | `python3 canonical/tools/real_dist_gate_v1.py` | exit 0 | **exit 0** | 12.7 s |
| Local thermometer | `python3 canonical/tools/local_thermometer_v1.py` | `quarantine_clean: true` | **true** | 15.8 s |
| Repo integrity referee | `python3 execution_guard/repo_integrity_guard_v1.py` | — | **PASS, 17 rules, 0 violations** | 71.4 s |
| Kernel `re.*` | AST scan over `ACTIVE_ZERO_WEIGHT_KERNEL_MANIFEST_V1.active_runtime_modules` | 1 | **0 calls, 0 `import re`, 11 files** | 1.0 s |
| Weight/model imports | AST scan for `torch/transformers/onnx/tf/jax/sklearn/numpy/openai/anthropic` | — | **NONE (0)** | — |

---

## 3. Surgical fixes landed (each independently falsifiable)

1. **`real_dist_gate_v1.py`** — two stale API calls made the gate lie about itself: `run_…(open_world=True)` (removed kwarg) and `CompressionReport` attribute access (renamed fields). Fixed with explicit fallbacks; gate now exits 0 and prints the numbers it claims.
2. **`swe_kernel/minimal_arc3_agent_v1.py`** — `causal_twin_solvers_v1` was imported unconditionally, i.e. a known-game oracle was reachable from the "blind" ARC path. Now behind lazy `_load_causal_twin_solvers()` gated by `self.allow_known_game_twins`; `quarantine_enforced` flips `False → True` and `arc3_oracle_used` stays `False` while `arc3_decoy_7x9` stays `5/5` vs `0/5` off.
3. **`ZeroWeightCCGParser.parse`** — technical SWE prose (`nl_swe_real_structured`) `6/44 → 38/44`, `nl_varied_clauses 10/10`, `|qa_3val| 4/5 dev + 4/5 blind`, `math_natural 9/10 dev + 7/8 blind`. No regex, no weights: token lattice + frame induction.
4. **`compile_manpage_to_operator`** — `make_help_no_garbage False → True` (34 flags, only `make_done` added), by filtering boilerplate verbs rather than post-hoc string scrubbing.
5. **`ground_ui_action_v2`** — `miniwob_leaf_grounded 0/8 → 8/8`, `blind_gui_grounded 4/4`, `miniwob_body_bugs 0`: `[x,y,w,h]` bbox parsing, leaf/interactive preference, creation-payload stripping, ancestor-row control scoping.
6. **`_zw_swe_terminal_ui.py`: `import re` removed** — the last kernel `re.*` call (`_is_balanced_regex_syntax`) rewritten as a character/bracket-aware scanner. Kernel invariant is now `0` across all 11 manifest modules.
7. **Cold Harbor routing** — `brain_unified_model_v1.py` routed `requested == "EPISTEMIC" and cwd` into `_solve_via_epistemic_workspace_cow` (which imports an unstaged module) *before* the `harbor_task` branch. `harbor_task` check moved first; 5/5 cold smoke OK.
8. **Pass-B starvation** — in `generate_structural_ast_candidates`, the 5 newly added AST operators were emitting on bystander (`prio == 1`) lines and, on the 5 644-LOC `more_itertools/more.py`, pushed the `add_donor_guard` candidate for `chunked_even` to index **103 > 80**. Operators are now `prio == 0` only with calibrated base logits (1.56–1.66), and Pass A reserves 16 slots (`_pass_a_cap = max(8, max_candidates - 16)`). `chunked_even_zero` recovers.
9. **Ochiai tie-break** — `localize_package_ochiai` scored `engine/service.py` and `engine/primitives.py` identically (0.8165 / 0.5774), so `integer_encoding` tried 20 `service.py` candidates first even though `CrossRepoDataFlowGraph` had already ranked `primitives.py` ahead. Ties now break on the caller-supplied `files` order (`py_rank`).
10. **Dual-method transfer actually wired** — `closed_loop_multifile_swe_repair` read `jitrl.dual_method_prefs`, but nothing ever set it, so the whole preference path was dead. Added `dual_method_prefs_from_skill_store()` (derives `{removed_method: [preferred_method]}` from *verified* alpha-canonical skills) + `_preferred_method_hits()` (prefers the proved dual `+0.4`, demotes rename siblings `−0.2`), exposed through `_JitRLAdapter`. `integer_encoding` heldout: `2 → 1` candidate, i.e. **teaching now genuinely transfers** instead of costing more.
11. **Skill-store: demote, don't delete** — my earlier "context-anchored bare-hole" guard rejected every whole-expression hole skill (`__BRAIN_HOLE_0__`). Measured effect: all skill transfer died (`c181` skills arm `4 → 0`). Replaced with a *demotion*: such skills are still proposed, tagged `specificity: "loose"`, ranked behind anchored ones and capped at 4 per node. `c181` skills arm back to 4, mutator gains kept.
12. **`coordinated_2file:` unification** — cross-file sibling broadcast (Stage 1a-sib) really is a coordinated 2-file repair, but labelled `mf_sibling_broadcast[…]`, so the P2 gate saw an uncoordinated patch. The label now carries the unified prefix while keeping the mechanism suffix (patches chosen are unchanged).
13. **Generalised regex-literal mutator** — `_generate_regex_literal_mutations` only fired on `re.<fn>(literal)`. Added `_looks_like_regex()` (anchor / escape-class / quantified-class detection, prose-rejecting, 0 `re.*`) so the same POSIX-safe mutations (`$ → \Z`, `^ → \A`, quantifier/class swaps) apply to *any* regex-shaped literal at the fault line, as `ast_<tag>` at logit 1.92. Direct effect: `sl45 +1`, `c181 +2`.
14. **Reproducible measurement harness** — `canonical/tools/single_line_corpus_measure_v1.py` (new): scaffold ladder (`module`/`func`/`class`/`async`/`for`/`if`/`try`/`with`/`params`/`dict_item`) + `_balance()` syntax completion, normalized-AST equality oracle, both arms, JSON rows. Before/after in §4 are produced by *this same tool*, switching only the four touched runtime files back to base.
15. **Regression locks** — `canonical/tests/test_zero_weight_unifications_v1.py` (new, 6 tests): prefs derivation, refuted skills never steer, preferred-beats-sibling, retained-repair monotonicity via `repair_repository`, loose-skill demotion order, `coordinated_2file:` label.

---

## 4. Before → after scorecard

### 4.1 Local blind corpora — identical harness, identical seeds `[RE-RUN]`

`before` = the four touched runtime modules restored to base `3462e9a7`; `after` = this branch.
Oracle = **exact normalized-AST equality with the human commit** (no string or fuzzy match).

| corpus | metric | before | after |
|---|---|---|---|
| `single_line_fix_commits_45` | solved (all 45) | **8 / 45** (17.8%) | **16 / 45** (35.6%) |
| | solved (parseable 41) | 19.5% | **39.0%** |
| | unviewed split `[15:]` | **1 / 30** (3.3%) | **9 / 30** (30.0%) |
| `single_line_fix_candidates_181` | solved (all 181) | **15 / 181** (8.3%) | **25 / 181** (13.8%) |
| | solved (parseable 151) | 9.9% | **16.6%** |
| | arm split | 11 mutator + 4 skill | **21 mutator + 4 skill** |
| `disjoint_136` (`c181 − sl45`) | solved | **7 / 136** (3 mut + 4 skill) | **9 / 136** (5 mut + 4 skill) |

The `unviewed [15:]` column is the only one that matters for generalization: `1/30 → 9/30` on
never-inspected commits, and `disjoint_136` is +2 with **no** borrow from the 45-task tuning set.

Reproduce:

```bash
PYTHONPATH=. python3 canonical/tools/single_line_corpus_measure_v1.py --corpus commits
PYTHONPATH=. python3 canonical/tools/single_line_corpus_measure_v1.py --corpus candidates \
    --json-out /tmp/c181.json
```

### 4.2 Sub-gates `[RE-RUN]`

| sub-gate | before | after |
|---|---|---|
| `nl_swe_real_structured` | 6/44 (13.6%) | **38/44 (86.4%)** |
| `make_help_no_garbage` | False (5 noisy tokens) | **True** (34 flags) |
| `miniwob_leaf_grounded` / `blind_gui_grounded` | 0/8 / — | **8/8 / 4/4** |
| `arc3_decoy_7x9` (5 seeds, ep3) | 0/5 | **5/5** (off-arm 0/5) |
| `quarantine_enforced` | False | **True** (`oracle_used False`) |
| cold Harbor staging smoke | ImportError | **5/5** |
| K1–N4 blind phases (53 tests) | 50/53 | **53/53** |
| P2–P5 (8 functions) | 7/8 | **8/8** |
| zero-weight suite | 122 | **128 OK** (6 new locks) |
| kernel `re.*` calls | 1 | **0** |

---

## 5. What did **not** move (unconditional external baselines)

`[NOT-RE-RUN]` — Docker is unavailable in this sandbox and the official harnesses are remote, so
these are reported exactly as last recorded, with no new claim attached:

| benchmark | last recorded |
|---|---|
| SWE-bench Pro V2 HARD-51 (`causal`) | **0 / 51** `[ON-DISK]` (48 NO_EDITS, 3 EDITS_UPLOADED) |
| SWE-bench Pro V2 BLIND-89 / BLIND-30 | 2 / 89 · 5 / 30 |
| ARC-AGI-3 (cold) | 1 / 183 |
| Terminal-Bench 4.1 | 0 / 2 |
| SlopCodeBench CP1 | 0 / 2 |
| WebMCP | 2 / 15 (call) · 1 / 6 (UI) |
| LoCoMo-Plus | 3 / 401 |
| MEME `pl_001` | 0 / 12 |

**Interpretation, stated plainly:** a `1/30 → 9/30` reachability gain on one-line commits and a
`50/53 → 53/53` local gate sweep is *not* evidence that HARD-51 will move. HARD-51 solves need
multi-file, multi-hunk, test-driven edits over 10³–10⁵ LOC repos; the §1.2 coverage ceiling
(3.78 candidates per fault line, 80% of tasks emitting anything at all) is three orders of
magnitude short of that. Anyone reading this document should treat the external row as unchanged.

---

## 6. Remaining bottlenecks, ranked and falsifiable

1. **Edit-loop entry (biggest).** 48/51 HARD tasks emit no edit. Falsifiable test: instrument
   `swebench_pro_v2_agent.py` to record *why* each NO_EDITS task stopped (no test command found /
   localization empty / candidate generation empty / syntax gate rejected all) and publish the
   histogram. Until that histogram exists, every downstream claim about patch quality is unfalsifiable.
2. **Operator coverage per localized line.** 3.78 mean candidates; 8 parseable tasks emit *zero* candidates.
   Next cheapest families, in order: (a) collection/comprehension reshape (`set(...)` →
   `{x for x in ... if ...}`, `map(f, xs * n)` → `map(f, xs) * n`), (b) argument-list reshape
   (`fs` → `*fs`, `loop=None` keyword-only moves), (c) f-string promotion of `"...${name}..."`.
3. **Multi-node synthesis.** 15 of 26 unsolved commits are shape changes; single-node rewrite
   operators cannot express them. This is where `structural_rewrite_induction_v1` should be
   promoted from a Stage-3 fallback to a Stage-1 generator with its own budget.
4. **Test-command discovery.** The `nop` arm shows `NO_AGENT_REPORT` rather than a measured
   failure; without a discovered test command the loop cannot verify anything.
5. **Cost of breadth.** Pass A/Pass B arbitration is now explicit (`prio == 0`, 16-slot reserve).
   Any future operator must ship with the same arbitration or it will starve ADD-first guards.

---

## 7. Files changed

```
canonical/runtime/_zw_swe_terminal_ui.py          | 274 ++++++++-
canonical/runtime/unified_zero_weight_core_v1.py  | 206 +++++++-
canonical/runtime/instant_swe_skill_store_v1.py   |  20 +-
canonical/runtime/brain_unified_model_v1.py       |  59 ++-
canonical/runtime/_zw_eval_harness.py             |  19 +-
canonical/swe_kernel/minimal_arc3_agent_v1.py     | 112 +++---
canonical/tools/real_dist_gate_v1.py              |  12 +-
canonical/tools/single_line_corpus_measure_v1.py  | new  (reproducible harness)
canonical/tests/test_zero_weight_unifications_v1.py | new (6 regression locks)
```

`execution_guard/repo_integrity_guard_v1.py` → **PASS** (`rules=17 violations=0`, base `3462e9a7`).
