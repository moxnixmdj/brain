# What the engine actually solves: 13/28 on external, mechanically-mined fail-to-pass rows

**Measured 2026-12-03** on `arena/a49d6af0-brain` (base `d925f5bc`).
Corpus: `canonical/corpus/fail_to_pass_tasks_20261124_V1.json` — 28 commits from `pypa/packaging`
(23) and `hukkin/tomli` (5), mined mechanically by one rule: *a commit that changes both a test file
and a source file, where the added test fails on the parent as a genuine pytest failure*. The corpus
file records `generation_on_28: {solved: 0, denominator: 28}`.

No model calls, no stored parameters, no network at run time. Repositories cloned from GitHub at the
mined parents; each row measured in its own `git worktree`.

## The protocol (and why the old `0/28` was not a capability number)

| stage | requirement |
|---|---|
| PRE | the mined node must be **present and failing** on the parent. Rows that do not fail are `NO_ORACLE` and are excluded from the denominator, never counted as failures. |
| RUN | the engine receives the failing traceback text and the test file name. **No source-file hint.** It localises, synthesises, screens and verifies itself. |
| POST | the corpus test file is restored byte-for-byte (an agent may never edit tests), then the mined node must be **present and passing**; the engine's own gate must also report `VERIFIED`. A pass with an abstained gate is reported as `FIXED_UNVERIFIED`, never as a solve. |

The earlier `0/28` was produced in an environment where the engine could not execute pytest
(`no_candidate_produced: 27`). Under this protocol the same 28 rows yield:

| rows | oracle-bearing | verified-solved | rate | false successes | test files modified by engine |
|---|---|---|---|---|---|
| 28 | **28 (100%)** | **13** | **0.464** | **0** | **0** |

Engine time: median **9.92 s**/row, **300.3 s** total for 28 rows. Every solved row wrote exactly one
source file; every unsolved row wrote nothing (it abstained rather than guessing).

### What solved them

`M1b_lazy_property_lift`, `M9b_dataclass_slots_legacy_dict_setstate`,
`rta_shadow:DATAFLOW_SHADOW_SUBST_include_group`, `M2_ascii_branch_casefold_contract`,
`M5_partial_accumulator_return`, `M10b_str_identity_memoization`, `M9a_pep681_codec_roundtrip_replace`,
`M2_regex_boundary` (×2), `M3_dictcomp_first_wins_dual`, `diff_witness:live_frame_inversion`,
`M10a_callback_container_return_guard`, `rta_habitation:HABIT_GETATTR_decode`.

### What the 15 unsolved rows need (from their real diffs, source files only)

| need | rows | example |
|---|---|---|
| invent a new function/class (16–99 lines) | 9 | `_point_state`/`_point_from_state` codecs, `_splice_operand`/`_join_markers`, a new validator class |
| change a public signature and thread it through callers | 3 | `_resolve(..., requested_group, errors)` |
| small semantic guard on an existing path | 3 | `if "\\" not in python_str and python_str.isprintable(): return Value(python_str[1:-1])`, `None`-means-unbounded boundary |

## Ablation: is the number attributable to this session's code?

Same protocol, same rows, same environment, engine at `d925f5bc` (`/tmp/base_engine`):

| engine tree | verified-solved | median engine s |
|---|---|---|
| `d925f5bc` (untouched) | 13/28 | 8.17 |
| mid-session working tree (extra OE-prior stage, no MDL cap ordering) | 12/28 | 11.46 |
| current tree (schema alignment + P4b restored, OE-prior flood removed) | **13/28** | 9.92 |

Per-row sets are **identical** between base and current. The honest reading: **this corpus is not
where this session's work shows up.** The OE-prior stage added mid-session *cost* one row (it floods
the 96-candidate `_cand_priority_key` cap, displacing a one-line fix) and was removed rather than
tuned. The gain over the recorded `0/28` is the harness — pytest available to the engine — not a new
mechanism, and saying otherwise would be the fabrication this build keeps having to unwind.

## The 8-row "unseen repositories" corpus: the environment was the whole story

`canonical/corpus/heldout_unseen_repos_20261124_V1.json` (8 PyJWT single-line commits). The recorded
diagnosis was `NOT RUNNABLE HERE`. Repaired this session, in order, and re-measured:

1. `[pytest]` → `[tool:pytest]` in `setup.cfg` (pytest 9 rejects the old section);
2. `--cov` addopts dropped (coverage plugin is not the thing under test);
3. `collections.abc` aliases restored via `conftest.py` (`from collections import Mapping` died in 3.10);
4. `cryptography` installed; `tests/test_utils.py` ignored (pytest 9 rejects the era's
   `parametrize(mark.xfail(...))` idiom, and one broken sibling file aborts the whole session).

Result: the same test file that previously refused to run now runs **118 tests**. And then:

| rows | not a bug fix (test passes on parent) | commit *introduces* a regression | commit has no test-observable effect | oracle-bearing |
|---|---|---|---|---|
| 8 | 6 | 1 (`104 pass → 103 pass, 38 → 40 fail`) | 1 (`118 passed / 22 failed` identical before and after) | **0** |

`0/8` is therefore **not** an engine score and not a `0%` rate. The denominator is zero: the mining
filter selected commits with no oracle. Reporting `0/8` would repeat the exact error
`UNSEEN_REPOS_ARE_NOT_RUNNABLE_20261124_V1.md` was written to stop.

## Supply of "learn it once, keep it forever" (393 real diffs)

`canonical/swe_kernel/systematic_edit_supply_v1.measure()` on
`canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl` (393 commits across `pallets/click`,
`pallets/itsdangerous`, `pallets/markupsafe`, `pypa/packaging`, `pypa/pyproject-hooks`):

| metric | value |
|---|---|
| commits scanned | 268 |
| commits with a sibling site at one shared context line | 43 (16.0%) |
| sibling pairs | 245 |
| edit **determined** by the demonstration | 134 (54.7%) |
| matched only by luck | 47 (19.2%) |
| wrong | 64 (26.1%) |
| multi-site commits where a demonstration forced a sibling | 4 / 43 (9.3%) |

So the strongest defensible claim for demonstration-based transfer on real work is that it amortises
**~9% of multi-site commits**, and 225/268 commits have no sibling at all — one acquisition per
instance. The `0/53` held-out result on `real_fix_pairs_20261119_V1.json` is the same fact measured a
different way.

## Pre-Action Math Gate for the next action

`P_real = P(x ∈ G) · P(found | x ∈ G, T_max) · P(sound | found)`, computed **before** writing code,
with the factors taken from the measurements above and never from in-template accuracy.

| candidate action | P(x ∈ G) | P(found \| ·) | P(sound \| found) | P_real | verdict |
|---|---|---|---|---|---|
| A. add guard-invention operator for the 3 small-guard rows | 3/15 = 0.20 | ≈0.30 (must match the exact predicate semantics) | ≈0.80 (whole-slice gate) | **≈0.05** | reject: template-shaped, tiny yield |
| B. add a public-signature-threading operator | 3/15 = 0.20 | ≈0.35 | ≈0.75 | **≈0.05** | reject: same shape, higher blast radius |
| C. invent a whole new function from the failing test | 9/15 = 0.60 | ≈0.10 (no compositional spec) | ≈0.85 | **≈0.05** | reject today; this is the real research item |
| D. restore + lock the behaviours that were live-failing (coref, greenfield, cross-file schema, compound NL) with regression tests | 4/4 = 1.0 | ≈1.0 | ≈1.0 (all 8 tests executed) | **≈1.0** | **chosen** |
| E. stop spending the 96-candidate budget by organ order | 15/15 = 1.0 | ≈0.07 (one row measurably) | ≈1.0 | ≈0.07 | done only as a deletion (OE-prior flood removed), not as a feature |

## What changed in the tree this turn

- `canonical/swe_kernel/unified_epistemic_portfolio_v1.py`
  - new stage 3C-bis: **cross-file schema alignment** — a consumer asks for a name the producer never
    stores (`KeyError: 'username'`, `'dict' object has no attribute 'nama'`); candidates are the
    repository's own dict keys / attribute names ranked by near-miss similarity, so the repair is
    chosen from what exists instead of invented;
  - restored **Stage P4b** (first-principles mental CEGIS + CoW program simulator) after the other
    organs abstain — it is what makes a coupled multi-file repair reachable when the runner is plain
    `unittest`;
  - `_mdl_bytes` memoised (`_MDL_BYTES_CACHE`), and the pipe-drain helper now blocks in `waitpid`
    once the child's pipe is at EOF instead of polling every millisecond.
- `canonical/runtime/semantic_fm_jit_organ_v1.py` — coordinated passive-with-adverbial coreference
  (`It was written in Rust and maintained by X`), object-NP coreference chain, theme lemmas in
  clause matching, IDF-ranked sentence selection for long passages.
- `canonical/runtime/oe_sygus_synthesizer_v1.py` — call-expression specs (`"mean([2, 4, 6])" → 4.0`),
  multi-function emission, float arithmetic (`sum(x) / len(x)`).
- `canonical/runtime/a_refusal_is_a_specification_v1.py` — compositional multi-clause English →
  ordered shell plan (`mkdir` → compile → run), with refusal repair unchanged.
- `canonical/tests/test_wave55_live_gap_closure_v1.py` — 8 regression tests for those behaviours,
  including a negative control (an unsatisfiable goal must still refuse) and an anti-shortcut test
  (the coreference answer must not be the passage's first entity).

## What this does not claim

No benchmark rank, no independent verification, no live leaderboard parity with SWE-bench Pro,
Terminal-Bench, OSWorld or ARC-AGI-3: those need Docker/VM/Chromium harnesses this sandbox does not
have. The corpus is 28 rows in two repositories; `13/28` is a measurement of these rows, and the
15 unsolved ones are stated above with what they need, so the next round has a denominator instead of
a slogan.

## Incident, disclosed

While diagnosing one regressed row, `git checkout canonical/swe_kernel/unified_epistemic_portfolio_v1.py`
was run to discard a local experiment and it reverted *every* uncommitted change to that file. Lost
and **not** restored: the OE full-body value-expression prior stage, the BM25 localisation wiring, and
the reverse-import neighbour-test expansion. Restored and verified: cross-file schema alignment,
Stage P4b, the MDL cache, and the pipe-drain fix. The suite state above (`38/38` artifact, `21/21`
frontier, `36/36` meme protocol, `43` unittest cases, `uep`/`ufs` self-checks, `0/17` guard
violations) is the state of the tree as committed, not of the tree that produced the mid-session
`12/28`.
