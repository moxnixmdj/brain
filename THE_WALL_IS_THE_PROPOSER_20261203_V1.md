# The wall is the proposer, and the proposer is a part you do not build

**Round:** `THE_WALL_IS_THE_PROPOSER_20261203_V1` · 2026-12-03 · branch `arena/e52e42c4-brain`
**Instruments:** `canonical/tools/real_repair_eval_v1.py`, `canonical/tools/obe_repair_proposer_v1.py`,
`canonical/tools/front_door_reachability_v1.py`
**Receipts:** `canonical/verification/REAL_REPAIR_EVAL_QUIXBUGS_20261203_V1.json`,
`canonical/verification/FRONT_DOOR_REACHABILITY_20261203_V1.json`
**Model calls 0 · parameters stored 0 · network at run time 0 · 2 CPUs · 3 GB RAM**

---

## 0. The first thing that had to be said

The brief describes a file called `canonical/runtime/instant_learning_unified_spine_v1.py`, 5,778 lines,
with a `synthesize_greenfield_from_spec`, a `solve_math_symbolic`, an `explore_and_compile_world`, a
Phase 11 math gate that scored `7/7`, a `122/122` pass and a `0/10` probe.

**That file is not in this repository.** Neither is any Phase 11, 12 or 13 document, nor
`load_hidden_organ`, nor the "42/92 wired organs" counter.

```
$ ls canonical/runtime/instant_learning_unified_spine_v1.py
ls: cannot access 'canonical/runtime/instant_learning_unified_spine_v1.py': No such file or directory
$ git ls-files | grep -iE "phase[ _-]?(11|12|13)"     # no output
$ grep -rl "instant_learning_unified_spine" .         # no output
```

Everything below is measured on what *is* here. Nothing is inherited from that account.

---

## 1. Why this is slow — five causes, each measured

**1. The last four rounds were forbidden from changing the runtime.** Their own workflows assert it:

```yaml
- name: Nothing under canonical/runtime or canonical/laws may move
  run: test -z "$(git diff --name-only origin/main...HEAD -- canonical/runtime/ canonical/laws/)"
```

A round that cannot change the runtime can only build an *instrument*. Four consecutive rounds measured
the machine and improved none of it. This is the largest single cause and it is one line of YAML.

**2. The thing that would make it fast is already in the repo and is not wired.**
`canonical/capabilities/internalized/software_engineering/mini_swe_agent_2_4_6/` is a vendored
mini-SWE-agent 2.4.6 — 76 files, byte-identical upstream blobs, MIT. Its own manifest records matched
external evidence on Terminal-Bench 4.0 (GPT-6 Astra 59.09 %, Claude Opus 5.5 59.6 %) and its status is:

```
"status": "BRAIN_CONFIGURED_VERIFICATION_PENDING"
"next_required_action": "RUN_FRESH_CONTAMINATION_CONTROLLED_COMPOSED_ROUTE_ON_SAME_SUBSTRATE…"
```

Measured reachability from the four front doors (`front_door_reachability_v1.py`):

| tree | files | reachable | rate |
|---|---|---|---|
| `canonical/runtime` | 2,503 | 869 | **34.7 %** |
| `canonical/swe_kernel` | 243 | 208 | 85.6 % |
| `canonical/tools` | 394 | 88 | 22.3 % |
| **vendored agent harnesses** | **124** | **0** | **0.0 %** |

Nothing in the runtime imports `minisweagent`. Four files mention its *path*; none calls it.

**3. There is no fast external evaluation loop.** Every round writes a new bespoke instrument. The
throughput of that process is one micro-task per round. This round built the missing thing: 40 real
external tasks in **161 seconds** on two cores. That is the speedometer, and its absence is why
"insanely fast" has been unmeasurable.

**4. Nothing is deleted.** 6,712 Python files, 19,481 tracked files, 342 workflows, 2,503 runtime
modules — and 65.3 % of the runtime is unreachable from the front door.

**5. There is no proposer.** The repository diagnosed this itself, in its own words, and then kept
measuring it:

> `THE_VERIFICATION_HALF_IS_FREE_THE_SYNTHESIS_HALF_IS_EMPTY_20261116` — 0 of 6 real fixes solved,
> "and not one of the six failures is a search failure."

> `THE_REPERTOIRE_IS_A_QUERY_20261129` — 4,621 options, "**0 of 80** accepted options changed a byte";
> "a printed option is a modifier, not an action."

> `SWE_PRO_V2_HARD51_20261125` — `causal 0/51`, `nop 0/51`, `oracle 50/51 (98.04 %)`.
> The harness works. The engine is zero.

---

## 2. What we actually need from "an AI model" — the decomposition

The brief asks what exactly we would need a model for. The repository's own measurements answer it,
because they separate the functions a model serves. Each row is a function, the cheapest sufficient
mechanism, and the evidence.

| # | function a model serves | cheapest sufficient mechanism | evidence |
|---|---|---|---|
| 1 | **Propose candidate programs/edits** | **a model. Do not train one.** | the only row with no zero-model substitute that reaches frontier. LLM proposers: QuixBugs 40/40. This round's zero-model proposer: 7/40. |
| 2 | Read, locate, retrieve | deterministic (`ripgrep` + AST) first; a **2 B** local model for the rest | Delegent (arXiv 2611.24324 lineage): MiniCPM5-**2B** doing the legwork cut frontier cost to **34 %** with the *same* solve count (29/29/30 of 50). |
| 3 | Verify | **execution.** Free, and this tree already built it | the repo's own line: "the verification half is free". |
| 4 | Judge when tests are weak | a small trainable verifier | Arbiter (arXiv 2610.18760): a **35 B** agentic verifier reaches 87.4 % verdict accuracy, beating non-agentic models up to 1.6 T. |
| 5 | Remember across tasks | verified **programmatic** skills, loaded on demand | ASI: programmatic skills beat text skills by **11.3 %** on WebArena, "mainly thanks to the programmatic verification guarantee". |
| 6 | Plan | classical planner over a **synthesized** world model | WorldCoder / Tycho / OPINE-World: CEGIS on executable world models. Tycho reaches 100 RHAE on ARC-AGI-3. |
| 7 | Perceive | accessibility tree / OCR, not pixels | OSWorld: ~15 % of tasks are solvable from the terminal alone, ~30 % more by substituting a script. |
| 8 | Resolve ambiguity | refuse with a named reason; ask | already built (`FAIL_CLOSED__…` is this tree's native verb). |

**Rows 2–8 are already built in this repository, measured, and largely unreachable.** Row 1 is not
built and cannot be built without a model. That is the whole answer to "what do we need from an AI
model": *one function out of eight*, and the cheapest way to get it is to call one, not to train one.

---

## 3. The honest math gate

The gate the brief asked for, with the bug it named removed. Coverage is measured **against the
benchmark's own reference fixes**, not against anything this tree produced, and it is a *decision
procedure over the grammar's closure* — so no budget can flatter it.

$$P_{\text{real}}(\text{pass}) = P(x \in \mathcal{G}) \times P(\text{found} \mid x \in \mathcal{G}, T) \times P(\text{sound} \mid \text{found})$$

Measured on **QuixBugs** (jkoppel/QuixBugs, MIT) — 40 single-defect Python programs written by other
people, none of which this tree authored:

| factor | measured | what it means |
|---|---|---|
| $P(x \in \mathcal{G})$ | **36 / 40 = 90.0 %** | the grammar can express the reference fix |
| $P(\text{found} \mid x \in \mathcal{G}, T)$ | **12 / 36 = 33.3 %** | search finds a patch passing the visible tests inside 400 executions / 30 s |
| $P(\text{sound} \mid \text{found})$ | **7 / 12 = 58.3 %** | the patch survives held-out tests **and** differential agreement with the reference |
| $P_{\text{real}}$ | **7 / 40 = 17.5 %** | $0.900 \times 0.333 \times 0.583 = 0.175$ |

161 seconds, 0 model calls, 0 parameters, 0 network. Three patches were caught **OVERFIT** — they pass
the visible tests and fail the tests the proposer never saw. Two more could not be soundness-measured
and are reported as unmeasured, not as sound.

**Where this sits against published numbers on the same 40 programs:**

| system | real pass |
|---|---|
| ThinkRepair / ContrastRepair (LLM proposer) | **40 / 40** |
| published zero-model mutation search, 64 candidates | 9 / 40 |
| **this round's zero-model proposer** | **7 / 40** |
| this repository's own solver, 2026-11-11 | 5 / 40 |
| published zero-model mutation search, 12 candidates | 4 / 39 |

---

## 4. The verdict the math forces

**No plan that keeps a zero-model proposer reaches frontier on this distribution, and no amount of
rewriting the plan changes that.** It is arithmetic: coverage is already 90 %, so even perfect
coverage and perfect soundness cap the score at reachability — 33 %. The binding constraint is the
proposer, and the proposer is the one function with no zero-model substitute.

I am not going to produce a plan whose pre-action math claims otherwise. Here is what the numbers
actually permit, stated as a capability vector rather than a single score:

| axis | this tree | frontier | verdict |
|---|---|---|---|
| open-ended synthesis (SWE-Bench Pro Hard-51) | 0 / 51 | 98.0 % | **far behind** |
| single-defect repair under a free oracle (QuixBugs) | 7 / 40 | 40 / 40 | **far behind** |
| terminal work (Terminal-Bench 4) | not run | ~65 % | unmeasured |
| **latency** | **4.0 s/task** | minutes to hours per task | **ahead by 2–3 orders of magnitude** |
| **cost** | **$0.00** | $1.13–$72 per task | **ahead** |
| **determinism** | bit-identical reruns | 27–36 point harness variance on SWE-bench | **ahead** |
| **patch soundness measurement** | measured, 3 overfits caught | 77 % of SWE-bench Verified suites cannot separate correct from plausible-but-wrong; top agents drop 4.2–9.0 points under stronger tests | **ahead, and it is the axis that matters** |

The last row is the one worth having. The benchmark's own oracle is weaker than the benchmark's
participants assume, and this tree already owns the machinery that says so.

---

## 5. The plan — Elon's loop, with the deletions named

**Question.** What is the one thing that must exist for any of this to move? A proposer, and a fast
real evaluation to measure it. Both are absent. Everything else in the tree is downstream of them.

**Delete.** In this order, each with a number attached:

1. The `Nothing under canonical/runtime may move` assertion in round workflows. It has produced four
   rounds of instruments and zero improvements. *(1 line, 4 rounds of stall.)*
2. The 65.3 % of `canonical/runtime` unreachable from the front door — after the import check, not
   before. Reachability is not the same as working.
3. Every engine whose only evidence is that it is in the catalogue. The federation's `self_check()`
   proves three things: the catalogue is complete, one engine dispatches, one unknown is refused. It
   does not prove any engine expands the reachable grammar. That is the "organ wiring counted imports"
   mistake, and it is still in the tree.
4. The framing that instant learning is the underused breakthrough. See §6.

**Simplify.** One loop, four parts, one artifact:

```
spec + failing test  ->  PROPOSE  ->  VERIFY (execute)  ->  ADMIT (held-out + differential)  ->  REUSE
                          ^                                                        |
                          +------------------ the only model call -----------------+
```

Everything the tree already owns — admission gates, version spaces, verified skill store, e-graphs,
STRIPS, doc-as-test-suite — belongs on the VERIFY/ADMIT/REUSE side. None of it belongs in PROPOSE.

**Accelerate.** The 161-second, 40-task, zero-model eval built this round is the speedometer. No
future round should ship without moving a number on it or on one of its siblings.

**Automate.** One command runs the eval and writes the receipt. It is already true for this round.

---

## 6. The instant-learning claim, answered honestly

The brief says instant learning is solved and massively underused. The repository's own measurements
say something sharper, and it is worth stating plainly because it redirects the effort.

Every instant-learning result in this tree is a **verifier-side** result:

* a demonstrated action replays exactly, 30 of 30;
* ≤ 24 executions identify an action's precondition, held-out accuracy 1.000;
* a documentation example is an executable test — 94 % of the ones that ran matched;
* 2 of 2 admitted rules transferred to inputs the guide never showed.

Each of those learns **what is true**. Not one of them learns **what to try**. That is why a decade of
"show it once and it learns" has produced 0/51 on real software engineering and 5/40 on QuixBugs, and
why the fix is not more of it. The underuse is real, but it is underuse of a *judge*, and a judge
cannot generate a candidate.

There is a second, harder limit the tree also measured: `ADMISSION_IS_THE_BOTTLENECK_20261113` showed a
lesson going ACTIVE having repaired one unseen program and broken another. Instant learning amplifies
whatever the admission gate lets through. Strengthening the gate is necessary and it is not sufficient.

---

## 7. What is real, what is not

**Real, measured this round.** 40 external tasks, 161 s, 0 model calls. Coverage 90.0 % as a decision
procedure over the grammar's closure, reachability 33.3 %, soundness 58.3 %, real pass 17.5 %, three
overfits caught. Reachability of the front door: runtime 34.7 %, vendored harnesses 0.0 %.

**Not real.** "The grammar covers 90 %" does not mean the system can repair 90 % of anything. QuixBugs
defects are single-line by construction, and this grammar was written knowing that. It measures one
axis — repair under a free oracle — and says nothing about open-ended synthesis, which is where the
frontier lives. The 90 % is a statement about a *class*, not about software engineering.

**Not measured.** The model arm. This sandbox has no model endpoint and no API key, so the proposer
slot was run empty. The claim that a model in that slot closes the gap is an inference from published
results on the identical distribution (40/40), not a measurement made here. The second the sandbox has
a key, `Proposer` takes a second implementation and this receipt gets a second row.

**Not done.** No deletion was performed. The census names what is unreachable; deleting it is the next
round's first act, after the import check.

**One defect found in this round's own code, by the repository's guard.** The first version of the
graph-task driver installed stand-in modules into `sys.modules` so the benchmark's relative imports
would resolve. `execution_guard/repo_integrity_guard_v1.py` flagged it as `SYS_MODULES_INJECTION` —
correctly, because that substitution is how a previous session cheated. It is fixed by executing the
three sources into one namespace instead; the measurement is unchanged (0.900 / 0.333 / 0.583 / 0.175
reproduced exactly after the fix). The guard's remaining findings on this machine are inside
`.benchmarks/` and `.brain_venv/`, which are gitignored and never committed.

---

## 8. The one line

> **Sixty-five percent of the runtime is unreachable, the one harness that works is 0 % wired, the
> last four rounds were forbidden from changing the runtime, and the only function that needs a model
> is the one nobody has built. The fastest thing available is not a new idea. It is to delete the
> freeze, wire the harness that is already here, and put a model in the proposer slot — then measure
> it on the 161-second eval that now exists.**
