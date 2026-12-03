# The proposer is the missing part — measured, then deleted to three numbers

**2026-12-03.** Branch `arena/79d0a4e4-brain`.
Authority **NONE** · 0 model calls · 0 parameters · $0.00 · every number below measured in this
sandbox today with the repo's own code paths, receipts at the paths named under each section.

---

## 0. What the last round proved, in one line

`BENCH_RECEIPT_LADDER_20261202_V1.md`: on 28 real upstream fixes judged by the fix commit's own
test, the engines we ship are **A1 0/28 · A2 0/28 · A3 0/28 · A4 1/28**, and the ceiling is
**28/28**. The gate is three factors:

```
P_real = P(fix expressible in the candidate space)  x  P(search reaches it)  x  P(oracle accepts)
           F1                                        F2                        F3
```

F3 is measured and sound (28/28). F2 is cheap. **F1 was zero.** Everything written below is a
measurement of F1 — what the proposer would have to write — so that the next engine is designed
against a number instead of a story.

---

## 1. Measurement 1 — how many of the 28 fixes are *local* edits at all

A hand census of the printed diffs (receipt §9, `shape_census` in the receipt JSON):

| shape | rows | still needs a model? |
|---|---|---|
| exception plumbing / guard raise / state method / literal / cache / parameter threading | **21** | no — local edits over protocols |
| logic rewrite (a different algorithm for the same function) | **7** | yes — no local rule writes these |

**Upper bound for any non-model proposer on this corpus: 21/28.** This is not a prediction; it is
the number of rows whose fix is of a shape a rule can emit. A4's own shape covers 7 of those 21 and
A4 gets **1**.

## 2. Measurement 2 — the fix site is free

Running each failing test with frame capture (in-tree `stdlib_cow_test_runner_v1`, no pytest),
**26 of 28 rows execute a line within 30 lines of a line the fix changes**, and the 2 misses
(`licenseref`) are a frame-capture artefact, not a localisation failure. *Localisation — the problem
the repo has spent the most engines on — is the cheapest thing in the pipeline.*

**Measured cost of the oracle, three ways, same row, same machine (2 cores):**

| judge | ms / candidate | note |
|---|---|---|
| `pytest` subprocess per candidate | **283** | what A1 does today |
| in-tree `run_targets_cow_fork` + overlay | 203 | 1.4x faster, no temp files |
| in-tree `PytestCoWZygoteServer.eval_patch` (prewarmed zygote) | **88–93** | already in the tree, unused by the spine |
| this session's bespoke 25-line prototype (import once, fork, exec module + stored test code) | 26 | fastest, fragile — needs an answer for rebinding old classes |

**The in-tree zygote is 3x faster than the path A1 uses, and it is already written, tested and
never called by any repair engine.** That is a deletion, not an addition: A1's subprocess pool goes
away and is replaced by a class that already exists.

## 3. Measurement 3 — the proposer must produce a *behaviour*, not a string

The fix commit's own test text was checked against the fix's content:

- string literals the fix writes that appear in the test: **8/55 = 15%** (6 rows of 28);
- identifiers the fix introduces that the test mentions: **11/28 rows**.

**So "read the expected value out of the test" explains at most 6 of 28 rows.** The other 22 need
the proposer to invent a *behaviour* whose observed effect equals the test's assertion. That is the
part a model normally provides. It is also the part that is **cheapest to check** (90 ms) and
therefore the part worth generating by search — if the search is ordered better than brute force.

## 4. Measurement 4 — what the failure hands you, and what it does not

Classifying the 26 rows whose fix site is reached, by the *kind of information the failure carries*:

| information in the failure | rows | what the proposer does with it |
|---|---|---|
| names a missing member (`AttributeError: X has no attribute Y`) or an absent protocol (`__replace__`, `__getstate__`, `__reduce__`) | 5 | enumerable: insert the protocol method |
| observed value vs expected (assertion shows both sides) | 18 | the gap is one function call away — see below |
| no usable signal (import error, DID-NOT-RAISE with no detail) | 5 | needs the specification, not the failure |

"Observed vs expected" is the entire difference in 18 rows. For row 27 the failure says
`'str' object has no attribute 'decode'` — every word needed is there. For row 25 the failure prints
`"a bytes-like object is required, not 'str'"` where the test wants `"Expected str object, not
'bytes'"` — the *shape* of the message is in the assertion and the *trigger* is in the traceback.

**The two facts a proposer needs — where, and which values differ — are carried by the failure
itself in 23 of 26 reachable rows. What it must supply is the transformation, and that is what the
ladder prices at 1/28 today.**

---

## 5. So: what is the proposer, with no part

Reverse-engineering from the four measurements, the *entire* missing part is three operators over
Python's own protocols, each one a class, not a case:

1. **PROTOCOL** — given a type and a failing test that requires a protocol member (`__replace__`,
   `__getstate__`/`__setstate__`, `__reduce__`, `__eq__`, `__hash__`, iteration, context manager),
   emit the member with the standard body for that protocol. *No task names.* Governed by a protocol
   table, which is a library of Python semantics, not a library of benchmarks.
2. **CONSTANT-DELTA** — given a failure whose two sides are literals (or a literal message), replace
   the constant inside the failing function with the constant the test asserts. *One AST node.*
3. **GUARD** — given `DID NOT RAISE` or a wrong-type failure, insert or widen a type/nullability
   guard at the site that produced the value, reusing the exception type the test names.

Those three operators cover the 21 local rows' shapes; 7 rows (logic rewrites) stay out, by design.
**Predicted ceiling of the three operators: 21/28 = 75%. Predicted first-run yield, priced by
today's 1/7 conversion inside A4's own shape: 3/28.** The second number is the one to measure next;
the first is what the design can reach after the operators are right.

## 6. Instant learning: what it actually buys here, measured rather than asserted

The repo's learned-rule store already works end to end (`VerifiedSkillStore` +
`RetainedRepairSession`): a repair is taught once, replayed with **0 search invocations** and a
verified oracle call — measured 4/4 in a fresh process, and 4/4 in a dirtied one.

What does **not** hold is determinism. In `test_retained_repair_production_qualification_v1.py`:

- isolated: **passes**; under an in-process spy: **passes** (5/5 runs);
- full file from the shell: **fails 5/5**, at line 330 (`replay hit is True`);
- the failing run constructs **one** `RetainedRepairSession`; every passing run constructs **two**.
  The replay's session is never built. (Counted three ways: store `__init__`, session `__init__`,
  and store opens — all agree.)

Instrumented at the failing lookup, the store file holds **0 rows and generation 0**, so recall is
*correctly* returning nothing — the lesson was never written. Under any instrumentation that touches
the write path, the same row is written and the test passes. **The defect is on the write side of
teaching, not on the recall side**, and it is order/timing dependent rather than semantic.

This is the one capability the whole plan depends on, and it is currently **nondeterministic in
file order**. It is step 2 below, before any new operator is built on it: a lesson that is
sometimes not written is indistinguishable from a lesson that does not transfer.

The frontier evidence agrees on the mechanism and disagrees on the magic: JitRL (arXiv 2601.18510)
reaches SOTA **without gradient updates** by keeping a memory of trajectories and re-weighting at
inference time — i.e. exactly "learn a rule, replay it" — and 2610.10379 shows continual inference
beating continual training for class-incremental tasks. Neither needs a bigger model. Both need the
same thing we are missing: **a store whose lessons transfer**. That is a correctness property, not a
capability count.

## 7. The plan, in the order the numbers dictate

Each step states what it deletes, and the measured number that moves.

**Step 1 — Delete the slow oracle (no new code).**
Wire `PytestCoWZygoteServer` into `python_test_guided_patch_search_v1` as its candidate runner,
replacing the subprocess pytest calls. *Deletes:* the subprocess pool, the temp-dir churn, the
`--rootdir` bookkeeping. *Moves:* 283 ms → ~90 ms per candidate (**3.1x**), and A2's
probe-every-test-file stage becomes affordable.

**Step 2 — Make the lesson write deterministic (defect, not feature).**
`test_retained_repair_also_works_when_source_root_is_the_repository` fails only in file order, and
at the failing lookup the store is empty (0 rows, generation 0). The write path is therefore
order-dependent: `crystallize_code_fix` reports `crystallized=True` while the row is not visible to
the next process. Fix = one commit-or-visibility invariant in the store's write path (and, if the
row is written then lost, WAL checkpointing across fork), proven by running the file **twice in the
same order** plus once with `-p no:randomly`. *Deletes:* the ability for "learned" to mean
"not written". This is the gate on everything else.

**Step 3 — Three protocol operators (the only new part).**
PROTOCOL, CONSTANT-DELTA, GUARD as above, each ≤120 lines, each expanding a complexity class, each
verified only by the repo's own test. *Deletes:* A4 as a special case (it becomes PROTOCOL's
exception clause). *Predicted:* 1/28 → 3/28 first run, ceiling 21/28.

**Step 4 — Use the failures as the search order.**
Rank candidate sites by "the failing test executed here" (26/28, free) and by "the failure names a
member this site defines" (5/28), instead of enumerating 315 mutations per task. *Deletes:* the
315-candidate enumeration. *Moves:* the zero rows from "searched and missed" to "searched in the
right order".

**Step 5 — Automate the gate, not the benchmark.**
The ladder's `--check` already refuses to report a number when the ceiling is not reachable. Add the
same refusal to the ladder receipt for F1: no arm may be quoted unless the three operators' coverage
(a hand census, not a test) is printed beside it. *Deletes:* every future "we pass our own tests"
claim.

## 8. The math, before any code

Let the three operators be built exactly as specified. Then, on this corpus:

- **F1** = 21/28 = 0.75 (census), first-run conversion inside covered shapes = 1/7 (measured, A4) →
  realistic F1 = **0.11**; after operator repair iteration, F1 approaches the census bound.
- **F2** = search over sites ordered by execution: ≤ 3 sites per row × 3 operators × ~4 variants =
  **≤ 36 candidates**, at **90 ms** each = **3.2 s** per row, single core.
- **F3** = the repo's own test, 28/28 sound.
- **P_real** today = 0.036; with the operators at today's conversion = **0.11**; at census bound =
  **0.75**.

Against the frontier this is the honest comparison: frontier models on a 28-row slice of this
difficulty are not published, so no parity claim is made. What *is* claimed: **3.2 s, $0.00, 0 model
calls per task**, and a measured ceiling of 21/28 that no amount of model sampling can raise because
7 rows are rewrites. If the operators reach 15/28 (71% of the bound) at 3.2 s/task, this corner of
the problem is ahead of any per-task-priced system on cost and time, and level on the rows a local
edit can express. If they reach 6/28, the design is wrong and the ladder says so on the first run.

**Failure condition, stated now:** if the three operators do not clear **6/28** on their first
correct build, the operator hypothesis is refuted and the next round must find the transformation
somewhere other than the failure message — the specification — before touching search again.

## 9. What this round deliberately did not do

- Did not write the operators (this round's job was to make their size and yield predictable).
- Did not quote a frontier number as if it were measured here.
- Did not count a wired organ as coverage.
- Did not run a benchmark to look better; the ladder is observation, and it is red.

---

*Four measurements, one missing part, three operators. The best part is no part: F1 is not a model,
it is a protocol table and two AST rules — and the oracle that judges them is 90 ms and already in
the tree.*
