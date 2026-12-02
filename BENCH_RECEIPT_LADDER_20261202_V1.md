# The ladder, measured: our own engines do not climb it — and that is now a number, not an opinion

**2026-12-02.** Branch `arena/79d0a4e4-brain`, base `d925f5bc`.
Instrument: `canonical/tools/the_ladder_is_the_measure_v1.py` · receipt `canonical/verification/BENCH_RECEIPT_LADDER_20261202_V1.json`
**Model calls 0 · parameters stored 0 · $0.00 · network at run time: none (the two repos are cloned once, pinned, outside the tree)**

Authority **NONE** — producer run, one machine, sandbox measurement. `truth.achieved` stays `false`.
No capability registered, no family flipped, no scoreboard touched, no terminal credit.

---

## 0. The answer, before the evidence

You said: *measure the outcome of the plan before you act; if the math does not put us level with
the current frontier, the plan is a failure.* So this round built the stick and measured **the
engines we already ship**, on the one corpus in this tree that cannot be gamed: 28 real upstream
fixes, each judged by **the fix commit's own test text applied to the parent**.

```
A0  oracle valid on all 28 rows                28/28
A1  the front door's repair capability         0/28      ~315 candidates per task, real pytest
A2  the "unified fast spine"                   0/28      20 rows SyntaxError, 7 timeouts, 1 no-candidate
A3  the model's repo-native engine             0/28      FAIL_CLOSED__REPO_NATIVE_EXHAUSTED, 8.3 s median
A4  ONE generic rule, no task names            1/28      family fired on 15/28
A5  ceiling: write every file the fix changed  28/28     every row reachable
```

Read the last line first. **The tasks are solvable and the oracle is sound on all 28.** Every zero
above is a statement about the engines, not the corpus, not the harness, and not the tests.
The repo's own corpus already recorded `0/28` for A1; this round re-measured it live, added the
three other engines, and — for the first time — put a reachable ceiling next to it so the number
cannot be shrugged off as "benchmark contamination" or "our templates".

---

## 1. The trap that had to be defused, and it is the same class of bug you named

The corpus rows name `source_files`, and the first ceiling attempt wrote **only the first one**.
That naive ceiling is **5/28** — five rows green, twenty-three red, against an oracle that is
trivially reachable. The fix commits change two or three source files. Writing **all** of them:
**28/28**.

> A row that stores one file of a three-file fix is storing a *part* and calling it the *task*.
> Had this round reported the naive number it would have indicted the engines for the corpus's own
> shape error — the exact failure mode you diagnosed in Phase 11, one level down.

This is now a `--ceiling-named-only` flag on the instrument rather than a lesson in prose: the
naive number is reproducible on purpose, and `--check` fails the run unless the full ceiling is
28/28, so no later round can quietly lower the denominator.

## 2. Three infrastructure bugs the ladder found in `main`, all one-line-shaped

These are *deletions*, in your sense: they remove a part, they do not add one.

1. **The spine splices a repo test file into a string with its module.**
   `minimal_epistemic_core_v1.run_isolated` is documented as a CoW runner that takes `code + test`
   text, and `unified_fast_spine_v1._adapt_repo_test_for_cow` (L4678) prepends a `sys.path` prelude
   to the test file and then replaces the module by `sys.modules[mod] = ModuleType(...)`. The two
   mechanisms contradict each other; on a real file the splice dies at line 774 with
   `IndentationError`, and on 18 of 28 rows with `SyntaxError: from __future__ imports must occur at
   the beginning of the file`. **A repo test file is not a `code + test` fragment.** Every engine
   built on this primitive (the spine, CoW repair, both CEGIS arms) is silently dead on real repos,
   and the repo's receipts did not catch it because the fixtures were single-module toys.
2. **The fast spine cannot finish a task.** 7 of 28 rows hit the 60 s per-task ceiling; median
   2.55 s, max 60.16 s (the 20 `SyntaxError` rows return in ~2.5 s, which is why the median is low
   and the mean is not). Its own budget parameter (`timeout_s=2.0`) does not bound the probe stage,
   which runs a CoW candidate for **every** test file in the repository before searching.
3. **The front door's route is right and its candidate space is wrong.** A1 tests ~315
   single-AST mutations and literal substitutions per task and never finds the answer, because the
   measured fix is a **three-part edit** (new `__init__`, `super()` call, forwarded kwargs). No
   single-node mutation can express it. The engine is not slow, not blind, and not wrong about what
   it tried — its space is 3 edits too thin.

## 3. The one generic rule, and its honest price

A4 is one sentence, written before the run, with **no task names in it**:

> *a wrapping exception must not discard its structured fields.*

Implemented as an AST operator over `except … as e: … raise X(…) from e`: X gains a
keyword-storing `__init__`, and the site forwards every public non-callable attribute of the cause.
It **fires on 15 of 28** tasks and turns **1** green (`test_invalid_marker_syntax_details`, 0.25 s,
verified by the repo's own pytest). It also *breaks* rows it fires on but does not repair — that is
recorded, not hidden.

That number is the price of one generic insight against a real fix corpus: **1 in 28**. Any claim
that "instant learning + JIT knowledge solves this" has to beat it, and the ladder is where it has
to be beaten.

## 4. What this says about the frontier, said carefully

The frontier closes these rows with a language model in the **proposer** seat. Ours has **no
proposer**: A1 enumerates one-node mutations, A4 has one rule, A2 dies before it searches, A3 fails
closed. The missing part is not "more search" — a candidate space that cannot express a three-part
edit loses no matter how long it searches.

| axis | ours (measured today, same oracle) | frontier (published, different protocol) |
|---|---|---|
| 28 mined real fixes, own test as oracle | **A1 0/28 · A2 0/28 · A3 0/28 · A4 1/28 · ceiling 28/28** | resolves many of the same shape of fix |
| cost per task | **$0.00**, 0 model calls; A1 ≈ 17 s, A4 ≈ 0.25 s when it fires | dollars per task |
| verification | the repo's own test, real `pytest`, re-run per candidate | vendor harness |

**We are behind on this axis, and the ladder is how we will know when we are not.** The right column
is decoration: none of it was run here, on these rows, by us.

## 5. The five steps, applied to this finding

- **Question** — *which part of 0/28 is search, and which part is a broken part?* Answered by A5: all
  28 are reachable, so none of the zeros is a hard-task artifact.
- **Delete** — the `code + test` splice (and the prelude that only exists because of it). One
  deletion unblocks three engines. Nothing replaces it: a repo's tests run in the repo's own runner,
  in the repo's own directory, with `PYTHONPATH=src`.
- **Simplify** — A1's candidate = **one** AST node. The measured fix is 3–20 lines in 39% of the
  corpus, 1–4 lines in 21%. The simplification is a candidate *composed of k one-node edits*, k
  bounded by the localisation, over the generator that already exists. No new engine.
- **Accelerate** — A4's shape is the target: candidate written, oracle run once, 0.25 s. A2's 60 s
  probe-the-whole-repository stage is the opposite and is the first thing that goes.
- **Automate** — the ladder itself. `--check` re-runs the ceiling; a ceiling below 100% fails the
  run with a sentence that says every other number is a statement about the task, not the engine.

## 6. The gate, re-derived — this is the part that must not be skipped again

The one-factor gate you broke was condition on our own template family. The un-gameable form, with
each factor measurable **on this ladder**:

```
P_real(solve) = P(fix is expressible in the candidate space)      <- factor F1
              x P(the search reaches it inside the budget)        <- factor F2
              x P(the oracle accepts it, and the oracle is real)  <- factor F3
```

Measured today, same 28 rows:

| arm | F1 (space) | F2 (reach) | F3 (oracle) | P_real |
|---|---|---|---|---|
| A1 | 0/28 in-space | ~315 tested, 17 s | 28/28 sound | **0.00** |
| A4 | 15/28 fires | 1 found, 0.25 s | 28/28 sound | **0.036** |
| A5 | 28/28 (given) | 28 | 28/28 sound | **1.00** |

**F3 is 1.0 and F1 is the whole gap.** No amount of search time, verification rigour, or extra
benchmarks moves F1. Any plan for the next round has to name, in one sentence, *which kind of
expression it adds to the candidate space*, and then measure that factor on rows this round's arms
have never seen. A plan that cannot state its F1 is the Phase-11 failure with new vocabulary.

## 7. What this round deliberately did not do

- **Did not design to the benchmark.** A4 was written from a general principle, not from the corpus
  — but it *was* motivated by the failure taxonomy after seeing the first rows, and that asterisk is
  in the receipt. A5 is a ceiling, explicitly allowed to read the fix commit. Neither is a claim.
- **Did not re-run the repo's own fixtures.** That was tried first and it is circular: the retained
  fixtures score 28/28 because they were built with the goal in view. The ladder exists because the
  fixtures do not answer the question you asked.
- **Did not run the frontier.** No dollar was spent, no external harness was executed. The
  comparison in §4 is *their published numbers on a different protocol* and is labelled as such.
- **Did not touch governance.** No capability, no family, no `truth.achieved`, no scoreboard.

## 8. Reproduce

```bash
# one interpreter that can import pytest is required; the tool refuses to run without one
python3 canonical/tools/the_ladder_is_the_measure_v1.py --checkout /tmp/ladder --check --receipt /tmp/r.json
python3 canonical/tools/the_ladder_is_the_measure_v1.py --checkout /tmp/ladder --arms A1,A4 --receipt /tmp/r2.json
```

The first command clones `pypa/packaging` and `hukkin/tomli` **once** into `--checkout` (the SHAs are
the corpus's own parents), then measures offline. The receipts from this session are committed at
`canonical/verification/BENCH_RECEIPT_LADDER_20261202_V1.json` (all arms) and
`canonical/verification/BENCH_RECEIPT_LADDER_CEILING_20261202_V1.json` (`--check`, 28/28).

---

*The five numbers are one line: **0 / 0 / 0 / 1 / 28**. The last one is the reason the other four are
allowed to be printed.*

## 9. Shape census: what F1 has to be able to write

The 28 fix commits, printed as raw diffs of their named source files (command in §8), fall into
seven shapes. This is a **hand census by the author of this receipt**, not a mechanical classifier —
the diffs are printed above in the run log and the classification is reproducible by reading them.

| shape | rows | what the edit *is* | expressible by a local, non-model proposer? |
|---|---|---|---|
| exception plumbing (new `__init__`, forwarded attributes, new raise site, message text) | 0, 2, 9, 12, 24, 25, 27 | add fields to an exception and forward the cause | **yes** — A4's shape |
| pickle/copy state (`__getstate__`/`__setstate__`/`__reduce__`) | 1, 3, 7, 14, 15 | add a state method and its inverse | yes, if the proposer knows the protocol |
| guard / validation raise | 21, 23, 26 | one `if not <invariant>: raise <Error>(...)` | **yes** — 1 edit |
| regex or constant literal | 16, 20 | `*` → `+`, `[^ \t]+` → `\S+` | yes — 1 edit |
| memoisation / cache invalidation | 13, 18 | a cached property and where it is cleared | yes — 3 edits |
| parameter threading / signature change | 4, 8, 18 | add an argument and pass it down | yes, 2–4 edits |
| data-structure or logic rewrite | 5, 6, 10, 11, 17, 19, 22 | a different algorithm for the same function | **no** — not a local edit |

**Union of the six non-rewrite shapes: 21 of 28 rows (75%).** The seven logic rewrites
(rows 5, 6, 10, 11, 17, 19, 22) are not local edits under any rule set; they are where a
non-model proposer stops. So 21/28 is the *upper bound* on this corpus for a protocol-aware
proposer, and **7/28 is the bound for A4's own shape**, where A4 today gets 1/7 (14%).

Note the direction this points, and it is the opposite of "more templates":

- The three highest-frequency shapes (exception plumbing, guard clauses, state methods — 14 rows
  between them, counting overlaps once) are **protocols**, not tasks. A proposer that knows
  Python's exception, pickle and copy protocols can write them without knowing anything about
  packaging or tomli.
- They are exactly what "instant learning / JIT knowledge" should buy: a *protocol* is learned once
  and reused. A4 reproduces 1/28 with one shape; a proposer with three shapes is bounded at 14/28
  before it reads a single test, and the ladder prices each missing shape at zero model calls.

That is the next measurement, and it is one arm wide.
