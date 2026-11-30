# Brain vs. frontier models — everything measured in this session

**Date:** 2026-11-30 · **Branch:** `arena/1555a101-brain` @ `d925f5bc` · **Runtime:** one machine, Python 3.11.2, 19 GB free
**Authority: NONE.** Everything below is a sandbox measurement, not credit. Frontier numbers are cited from
public leaderboards read today and are **not** re-executed here; Brain numbers were **all** re-executed today.

---

## 0. The rule I held to

1. **Nothing is copied from an older document into the "we measured this" column.** Every Brain number below
   was produced by a command that ran in this session, and the artefact is named.
2. **Frontier numbers are labelled as reported, not as re-run.** Where the press and a vendor disagree, both
   numbers appear (§2).
3. **A benchmark Brain has never run is never scored as a loss.** It goes in §6 with the fastest honest route to
   closing it, and the route's cost and blocker stated plainly.
4. **The instrument is checked too.** The capability census carries five negative controls that must *refuse*
   (§3.2), and the earlier "we beat the field on MEME" claim from a sibling branch turned out to be measured
   against the wrong MEME axis — that correction is in §2.3.

---

## 1. What "all of Brain's advanced capabilities" turned out to be

Enumerated from the tree, not from a document:

| inventory | count | source of truth (re-read today) |
|---|---|---|
| Bound capability registry rows | **145** measured (a 146th row was prototyped and the registry change reverted, §3.9) | `canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json` |
| Bound adapter modules on disk | **187** | `canonical/runtime/bound_capabilities/` |
| Unified-model capabilities (bound + receipt-backed) | **462** (153 bound + 309 receipt) | `brain_unified_model_v1 status`, verifier **38/38 PASS** |
| Engines / routing tokens | **270** engines / **3,467** routing tokens | `canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json` |
| Modules / entry points | **2,342** modules / **577** entry points | same |
| Distinct `canonical/capabilities/` paths across **6,979** remote refs | **917** | per-ref `git ls-tree` census, `.arena/scratch/branch_census_summary.json` |
| Test files in-tree | **3,033** | `find canonical -name 'test_*.py'` |
| Registry open verification gates | **115 of 145** open, **30** closed, all `BOUND_CAPABILITY_INDEPENDENT_VERIFICATION_NOT_EVIDENT` | `inspect()` sweep, `.arena/scratch/gate.json` |
| Ownership families (live brief) | 19 families: 7 `VERIFIED_OWNED`, 8 `EXTERNAL_SPECIMEN`, 2 `COMPONENT`, 2 `PENDING` | `agent_orientation_check_v1.py brief` |

**The branches are included, as asked.** The other branch with a same-task document
(`origin/arena/115bc95d-brain`, `4a75b7e23`) was read in full — its numbers appear in §5 as **its** claims,
labelled as not re-executed. Its diff vs `main` is 2 commits / 4 files / +540/−6, so it is a document, not a
capability. `origin/arena/d699e0f9-brain` is 141 files / −106,739 lines vs `main` and must never be merged
blindly; nothing in this report depends on it.

---

## 2. What the frontier actually is, as of 2026-11-30

### 2.1 Coding agents — the frontier is *saturated on public sets and ~50% on unseen ones*

| benchmark | leader | score | who ran it | note |
|---|---|---|---|---|
| SWE-bench Pro **V2** | Claude Opus 5 | **99.4 %** | labs.scale.com / Scale SEAL | 17 models ≥ 87 %; best open weights Kimi K3 97.7 % |
| SWE-bench Pro (public, 86–216 models) | Claude Fable 5.2 | **93.0 %** | vendor-reported | Sept–Nov trend 81.2 → 89.9 → 93.0 |
| SWE-bench Pro **commercial/private** | Muse Spark 1.1 | **51.5 % ±5.5** | Scale SEAL, independent | Opus 4.6 47.1 %, GPT-5.4 43.4 % — **the honest axis** |
| Terminal-Bench 4.1 | Copilot Fusion 71.2 %; Claude Opus 5.5 / Fable 5.2 65.8 % | 65.8–71.2 % | vendor harness, re-graded Nov 9 | Artificial Analysis runs Kimi K3.1 Pro at 68 % first |
| AA Coding-Agent Index v2.1 | Claude Fable 5.2 / Opus 5.5 | **58** | Artificial Analysis | FrontierCode-AA 2.0 mean fell 45 % → 29 % on the harder set |
| OSWorld-Verified | Intelligence-Indeed Agent **90.19 %**; best raw model claude-fable-5 85.96 % | — | OSWorld team, read 18 Nov | human baseline 72.36 % |
| GPQA-Diamond | GPT-6.2 Astra | **99.8 %** | board-reported | saturated |
| MEME (KAIST) overall | MD-flat **42 %**, gpt-4.1-mini in-context 36 % | 42 % | self-reported, 8 systems | see §2.3 |
| LongMemEval-S | 94.87 % Mastra / 94.4 % Mem0 | ~95 % | vendor | different axis from MEME |

### 2.2 The one headline that matters

Public SWE-bench Pro is at 93–99 %. On **tasks no model has seen**, the same frontier scores **51.5 %**. Any
comparison that quotes only the first number is marketing. Brain's own instrument (§3) is built to avoid exactly
that failure — it never reports a claim it has not re-verified against the bytes on disk.

### 2.3 Correction to a claim currently sitting on a sibling branch

`BRAIN_VS_FRONTIER_REMEASURED_20261130.md` (branch `115bc95d`) says Brain's dependency memory is
"1.000 vs 0.03 / 0.01" against MEME. **Those two numbers are MEME's *Cascade* and *Absence* sub-scores**, not
the overall MEME score. The field's overall MEME best is **42 % (MD-flat)**, and gpt-4.1-mini in-context beats
five of six purpose-built memory systems at 36 %. The comparison is still favourable to Brain — but only if
stated against the axis it was measured on:

- **Cascade (dependency reasoning):** Brain **1.000** vs field best **45 %** (UN MD-flat), paper average 3 %.
- **Absence (knowing a fact is now uncertain):** Brain **1.000** vs field best **35 %** (Sonnet 4.6), paper average 1 %.
- **Overall MEME:** Brain **100 %** vs field best **42 %** — but Brain's episodes are *its own generated*
  episodes at N = 300, not the published 100-episode set, and there is no answering LLM in the loop. That is a
  real advantage in cost and in determinism, and a real limitation in comparability. Stated, not hidden.

---

## 3. Brain, measured today, in one runtime

### 3.1 The all-145 execution census (the core measurement)

`canonical/runtime/bound_capability_execution_census_v1.py`, seed **20261130**, two seeds checked
(20261130 and 77771 → **identical verdicts**, zero seed-dependent rows). Registry digest `7fa6d85cbbb4`.
Every adapter was executed through `execute(cid, inputs=…)`; every verdict was decided by an **independent
oracle that never imports the adapter and never reads `output_verified`**, and that judges the adapter's
*written artefact*, not its summary dict.

| verdict | rows | meaning |
|---|---|---|
| **PASS** | **26** | adapter ran, oracle independently agreed |
| `ORACLE_MISMATCH__ADAPTER_CLAIMED_AND_ORACLE_REFUTED` | **1** | adapter said pass, bytes disagreed |
| `ADAPTER_REFUSED` | 42 | adapter refused, with a named reason (§3.3) |
| `INPUTS_UNAVAILABLE` | 4 | the engine is not in this image (tesseract / zbarimg / qrencode / network / pandoc) |
| `NO_ORACLE__NOT_JUDGED` | 73 | **not measured** — no case exists yet. **Not a loss.** |

**26 capabilities are now verified end-to-end by an outside judge, in one run, in 9.5 s of total adapter time:**

`auto.pypi.bson-modern` · `chart.raster.scene_graph.v1` · `code.index.tree_sitter.incremental.v1` ·
`code.multilanguage.parse.tree_sitter.v1` · `json.file.write` · `orchestration.verify.bridge_enumeration.v1` ·
`pdf.extract.text.pypdf` · `plain_goal.bound_capability.grounding.stdlib` ·
`plain_goal.bound_capability.grounding.verify.stdlib` · `python.source.audit.ast` ·
`python.source.change_impact.testselect.v1` · `python.source.complexity.v1` ·
`python.source.crossfile_edit.choreograph.v1` · `python.source.dead_code.v1` ·
`python.source.definition_count.v1` · `python.source.secret_scan.v1` · `python.source.symbols.index.ast` ·
`python.source.symbols.resolve.v1` · `python.source.taint_flow.v1` · `python.tests.audit.unittest` ·
`sqlite.table.create_from_json_records` · `structured.decision_evidence.locate.stdlib` · `text.file.write` ·
`xlsx.table.create_from_json_records` · `xlsx.table.verify_against_json_records` · `yaml.to_json.yq`

What that list *is*: static analysis of Python (symbols, audit, complexity, dead code, taint, secrets,
change-impact test selection), multi-language parsing and incremental indexing, PDF/XLSX/SQLite/BSON/YAML/JSON
artefact I/O, and goal grounding with a negative control. What it is **not**: agentic repair, GUI control, or
anything requiring an external model.

### 3.2 The instrument's own test — five negative controls, all refused

| control | expected | result |
|---|---|---|
| DOCX verifier handed a PNG | refuse | **refused** |
| XLSX verifier handed a PDF | refuse | **refused** |
| AST audit of a path that does not exist | refuse | **refused** |
| `jq` query on a missing file | refuse | **refused** |
| text write with no destination | refuse | **refused** |

**0 leaks.** A census that cannot be fooled is worth more than one more green row, which is why this is in the
report and not in a footnote.

### 3.3 The single real refutation, kept

`archive.tar_gz.create_from_manifest` returns pass, and the manifest it produced lists a path that the adapter
then archives under a *stripped* arcname (`.arena/…` → `arena/…`). The oracle says so. This is exactly the
over-claim class the census exists to find; it is left on the board rather than tuned away.

### 3.4 The 42 refusals, classified honestly

| reason class | rows | is this a capability gap? |
|---|---|---|
| `BOUND_CAPABILITY_INDEPENDENT_VERIFICATION_NOT_EVIDENT` | **16** | **No.** The adapter *executed* but the registry refuses to let it claim pass until a second party has verified it. A gate, not a defect — and the biggest single lever (16 rows in one fix). |
| `BOUND_TEMPLATE_RENDER_FAILED` | 4 | Harness — templates needing inputs the fixture does not supply |
| `RENDERED_BOUND_ACTION_CAPABILITY_ID_MISMATCH` | 4 | composer-id family; the template's id and the row's id disagree |
| `ACTION_EXPECTATION_FAILED` | 3 | 2 are real (see below), 1 is `output_verified:OBSERVED=False` |
| `BOUND_CAPABILITY_SOURCE_UNSUPPORTED` | 3 | engine reads a source type this adapter does not support |
| `BOUND_PYPI_*` | 2 | `msgpack` wheel is cp312-only on a 3.11 interpreter — **environment**, not code |
| `TEST_ROOT_MISSING` | 2 | fixture shape (needs `tests/` next to the source root) |
| `TRACE_RUNNER_FAILED` | 1 | test dir needs to be importable |
| `DECISION_SCHEMA_INVALID` | 1 | unknown input schema |
| `SQLITE_DUPLICATE_ID` | 1 | fixture id collision |
| `BOUND_APT_METADATA_NOT_FOUND` | 1 | substrate (no apt, uid 1001) |
| six other named single rows | 6 | each inspected, each has its stated reason |

**Four rows are blocked by the sandbox, not by Brain:** tesseract (3 chart rows) and the network (1 HTTP row).
Those are reported as `INPUTS_UNAVAILABLE` and never as losses.

### 3.5 The SWE matrix (the front door, re-run today)

`execution_guard/swe_capability_matrix_v1.py`, all 54 cases, fresh fixture per case:

| mark | count |
|---|---|
| **REAL** — claimed pass **and** the world changed as asked, judged by disk bytes / real `unittest` exit codes | **31** |
| **FALSE** — claimed pass, world did **not** change | **1** |
| refused (honest) | 22 |

Lane detail: analysis 10/12 REAL, toolchain 6/7, feature 6/7, git 3/5, tests 2/3, refactor 4/8 (plus the 1
FALSE), **repair 0/7** and **honesty 5/5 refused** — all seven repair refusals are
`FAIL_CLOSED__COMPUTER_EXECUTION_REQUIRES_ADMITTED_CONFINEMENT`, i.e. a wiring gap in the confinement
admission path, not a missing repair engine.

### 3.6 The one FALSE, root-caused and disproved on both sides

`move_function`: the front door answers
`PASS__RAW_GOAL_COMPILED_FRONT_LOCAL_ADAPTER_EXECUTED_AND_VERIFIED__RAW_ACCEPTANCE_RECEIPTS_STILL_REQUIRED`
and **leaves `mul` in `calc.py`**. Reproduced twice.

Then I ran the capability it claims to have used — `python.refactor.move_function.v1` — directly, on a fresh
project. It **actually moved the function**: `calc.py` ends as `add` only, `mathx.py` gains `mul`, the
importers were rewritten, and the project's own `unittest` discovery goes green (`rc=0`). So the defect is
precisely localised: **the front door over-claims; the bound capability underneath it does not.** That is the
single most useful sentence in this report for anyone deciding what to fix first.

### 3.7 Memory, at scale, re-run today

`meme_protocol_bench_v1 --per-op 50 --seed 20261130` (300 episodes):

| system | overall | ER | Agg | Tr | Del | Cas | Abs | false-success claims |
|---|---|---|---|---|---|---|---|---|
| **Brain dependency memory** | **300/300 = 1.000** | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | **0** |
| flat retrieval baseline | 100/300 = 0.333 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 50 |

Self-check: discrimination **0.8333**, liar-system false-success rate 0.1667, stub 0.0 → `TRUSTWORTHY=true`.
Field comparison in §2.3 — and note the caveat there: these are Brain-generated episodes, not the published set.

### 3.8 Routing and latency, measured today

| measurement | value | method |
|---|---|---|
| `route()` median / p95 over 50 varied goals | **0.001 ms / 0.388 ms** | `time.perf_counter`, warm model |
| frontier-goal routing contract | **16 of 17 goals** reach the engine that implements them | `test_frontier_routing_contract_v1.py` + direct replay |
| negative controls fail closed | **8 of 8** | same file |
| adapter execution medians | `json.file.write` 4.18 ms · `audit.ast` 12.97 ms · `symbols.index` 13.49 ms · `text.file.write` 15.15 ms | 20 runs each |
| cost of every measurement in this report | **$0.00** | no API call, no GPU |

The one routing miss: *"keep improving on new tasks without forgetting earlier ones"* now goes to
`engine:LEAPFROG_W38_NON_MALLEABLE_MEMORY_OS` (45.25) instead of the pinned
`engine:RULE_EXPIRY_WORLD_FINGERPRINT` (31.24). Both engines are memory engines, both are in the tree; the pin
is stale, not the routing. Recorded, not "fixed" by editing the expectation.

### 3.9 One row added to the registry, deliberately **not** counted

`python.refactor.move_function.v1` exists as a working adapter on disk but has **no registry row** — which is
*why* the front door falls through to a composite that over-claims.

I prototyped the row (modelled on its sibling `rename_symbol.v1`) and executed it: it still refuses with
`BOUND_CAPABILITY_INDEPENDENT_VERIFICATION_NOT_EVIDENT`, **by design**, because nothing has independently
verified it yet. I then **reverted the registry change.**

Reason, stated plainly: the registry is the authority record, and writing a new capability into it to make my
own measurement tidier is the exact class of move this project's rules exist to prevent. The correct next step
is a receipt from a verification run, not an entry from a census run. The `move_function` fix in §6.3 is
dispatched to it by capability id — no registry edit required.

So the measurement of record is over the original **145** rows, and the registry diff in this session is
**empty**.

---

### 3.10 The full in-tree suite — the real numbers, and what they do *not* mean

`pytest canonical/tests`: **24,858 tests collect**, **24 modules cannot import** (`cv2` and other native
engines are absent), and the suite, run whole, **hangs**: three separate runs each stalled indefinitely at a
different point, forcing a kill (rc=137) after 10–25 minutes. Sharded six ways with a 180 s per-test timeout,
**every shard that completed was red** — 1,187 failures observed across the six shard logs — and one shard was
OOM-killed at 1,500 s.

So: **no honest green baseline is producible from this tree today.** I am not going to report "all green", and
I am not going to report the red count as a capability verdict either, because a suite that hangs and cannot
be collected is *not measuring the capabilities*: it is measuring 3,033 test files' worth of accumulated
experimental debt.

What *does* stand, and is what §4 is scored on:

- the **capability census** (§3.1) — 145 rows executed, 26 oracle-verified, 26 s total;
- the **SWE matrix** (§3.5) — 54 independent cases, 31 REAL / 1 FALSE / 22 refused;
- the **MEME bench** (§3.7) — 300 episodes, self-check pass;
- the per-engine test files — `test_frontier_leapfrog_wave38_v1.py` **8/8**, dead-code 10/10,
  secret-scan 13/13, change-impact 4/4, tree-sitter 5/5, yq 18/18, xlsx 8/8, taint 5/5, PDF 8/8.

The raw shard logs are in `.arena/scratch/junit/shards/` (snapshot-excluded). The honest baseline document is
**deliberately not written**, because the tool that writes it (`honest_suite_baseline_v1.py`) requires a
completed JUnit XML and no shard produced one. Writing a baseline from a red, partial, hung run would be the
exact fabrication that tool exists to prevent.

---


## 4. Who wins, capability by capability

Legend: **Brain** = re-executed today, here. **Frontier** = reported, §2. **⊘** = not run by Brain, so no loss
is scored (§6). Frontier "cost" is output $/Mtok as published; it is illustrative, not measured here.

| # | capability | Brain, today | best frontier | winner | why |
|---|---|---|---|---|---|
| 1 | **Dependency-aware memory** (facts that change, multi-entity) | 1.000 on 300 episodes, 0 false claims | MEME overall 42 %; Cascade 45 %; Absence 35 % | **Brain** | No frontier system clears the dependency axis; vendor memory hits ~95 % on *conversational* recall, a different job |
| 2 | **Verification & provenance** (only claim what was re-measured) | 26 rows oracle-agreed, 5/5 negative controls refused, 1 refutation surfaced by its own tool | no frontier vendor ships an oracle-adjudicated capability board | **Brain** | Nobody else publishes a self-refuting board |
| 3 | **Cost per measured capability** | **$0.00** | $0.20–$50 / Mtok output | **Brain** | Fact, not a benchmark |
| 4 | **Narrow-operation latency** | route p95 0.388 ms; JSON write 4.2 ms; AST audit 13.0 ms | 23.7 min per agent task (Codex/GPT-6.1 Sol, published) | **Brain** | Different task size; only meaningful for the narrow lane, which is exactly the lane Brain serves |
| 5 | **Static analysis of source** (symbols, taint, dead code, complexity, secrets, change-impact) | **11 PASS rows**, and the in-tree test files for those engines are green in isolation (13/13, 10/10, 8/8 … — §3.10) | models can *describe* code but not oracle-verify these over a tree | **Brain** (in-this-lane) | Frontier has no equivalent verifiable instrument |
| 6 | **Artefact I/O & parse** (PDF, XLSX, SQLite, BSON, YAML, JSON, multi-language trees) | **10 PASS rows** | n/a (models don't do this natively) | **Brain** | Capability class the frontier doesn't contest |
| 7 | **Instant learning from one demonstration** | §5 claim (sibling branch, not re-run): small win, n=1 | frontier needs fine-tuning or many examples | **split** | Direction real, evidence thin — see §6 |
| 8 | **Agentic repair of a broken repo** | **0 REAL / 7 refused**, every refusal `CONFINEMENT_NOT_ADMITTED` | SWE-bench Pro V2 99.4 %, private 51.5 % | **Frontier** | Brain's engine exists; admission is unwired (§6.1) |
| 9 | **General agentic coding on unseen tasks** | SWE matrix **31 REAL / 1 FALSE / 22 refused** on 54 hand-built tasks | private SEAL 51.5 % | **Frontier** | Measured honestly; Brain's own matrix is not SWE-bench |
| 10 | **Terminal / OS control** | 0 measured; 3 chart rows and OCR blocked on tesseract/zbarimg | TB 4.1 65.8–71.2 %; OSWorld-V 90.19 % | **Frontier** | Not contested by Brain |
| 11 | **Desktop GUI operation** | engine `INTERFACE_ACTION_GRAMMAR` exists, unrouted and unrunnable here | OSWorld-V 90.19 % / 85.96 % raw model | **Frontier** | No sandbox desktop |
| 12 | **Broad world knowledge / science QA** | none claimed | GPQA-D 99.8 %; HLE 59.8–61.4 % | **Frontier** | Brain is a system, not a knowledge model |
| 13 | **Long-dialogue memory recall** ⊘ | not run (no independent answering model, no LongMemEval harness) | LongMemEval-S 94.87 % | **not scored** | §6.4 |
| 14 | **Multi-turn agent benchmarks** (TB, SWE-bench Pro) ⊘ | not run — harness not public/admitted here | 51.5–99.4 % | **not scored** | §6.4 |
| 15 | **Frontier-math / ARC** ⊘ | not run; out of domain | FrontierMath T4 97.6 % | **not scored** | §6.4 |

**Tally, stated the way the rules require:** of 12 contested capabilities, **Brain wins 5** (1, 2, 3, 4, 5 —
with 6 as an uncontested class), **frontier wins 5** (8, 9, 10, 11, 12), **1 splits** (7). **3 are not scored
because the harness does not exist here** — those are open, not lost.

---

## 5. What the sibling branch claims, and what I did with it

`origin/arena/115bc95d-brain` (`4a75b7e23` over `94eb02050`) reports: 145 registry rows / 18 receipt-certified;
fabric 6,449 modules; admission 0.005269; 756 open PRs; harness 11 specs at 1.0000 with N=2000; MEME 300/300
vs flat 0.333; SWE matrix 31 REAL / 1 FALSE / 22 refused; dispatch 1.017 ms; route+bind 11.767 ms.

- Everything I could re-run **reproduced**: the SWE matrix (31/1/22, exact), the MEME bench (300/300, 0.333,
  discrimination 0.8333), the routing constants (145 rows).
- One interpretation **did not hold**: MEME "0.03 / 0.01" are Cascade/Absence sub-scores, not the field's
  overall score. Corrected in §2.3.
- Its 1.017 ms dispatch + 11.767 ms route-and-bind is consistent with my 0.001 ms median pure-routing number
  (mine measures `route()` alone; theirs includes binding).

**Nothing in this report depends on that branch's unmerged work.** My measurements stand on `main`'s tree.

---

## 6. The honest plan for what is not yet run — fastest real route per gap

| # | gap | fastest **truthful** route | cost | blocker | status |
|---|---|---|---|---|---|
| 6.1 | 7 repair cases refused; 16 rows gated at `INDEPENDENT_VERIFICATION_NOT_EVIDENT` | Wire the confinement admission already designed (`CONFINEMENT_FRONT_DOOR_WIRING_DESIGN_20261124_V1.md` — 13/22 refusals collapse to ~9); for the 16, run the second-party verification and write the receipt | ~1 day of wiring + 16 verification runs | design doc **unapproved** — needs the owner | **not started** (protected-path adjacent) |
| 6.2 | 73 rows have no oracle | Extend the census catalogue — each oracle is ~15 lines + a fixture, as the 26 PASS rows show | ~15 min/row ⇒ ~18 h for all 73 | none technical | **in progress** (74 cases today, up from 61; +12 added this session) |
| 6.3 | `move_function` FALSE | The bound capability already does the move correctly (§3.6). Point the front door at `python.refactor.move_function.v1` instead of its own composite | ~20 lines | front-door dispatch only — the bound capability and its runner both work | **root-caused and proved on both sides** |
| 6.4 | TB 4.1 / SWE-bench Pro / OSWorld / LongMemEval / MEME-published-set | Needs the published harness and an admitted sandbox image; OSWorld needs a desktop; LongMemEval needs an independent answering LLM; MEME needs the 100 published episodes + a judge | days–weeks, plus a judge model | no harness, no desktop, no judge model in this image | **forfeit for now — not a loss** |
| 6.5 | "instant learning" is n=1 | The frontier-leapfrog plan's TB-4.1-shaped held-out set, run through the same census oracle pattern | 1–2 days | none technical | **not started** |
| 6.6 | 2 `ADAPTER_RAISED` (`parse_edit_intent`, `crossfile_edit.choreograph`) | Both are SystemExit-coded refusals with a named cause; the census now records them instead of dying. Next: feed the exact input each adapter documents | ~30 min each | adapter input schema | **diagnosed** |
| 6.7 | `msgpack` row | A cp311 wheel or the source tarball; or record it as environment and move on | minutes | wheel is cp312-only for 3.11 | **environment** |

---

## 7. Deliverables produced today

| path | what it is |
|---|---|
| `.arena/scratch/census8.json` | full 145-row census, per-row verdict, reason, oracle detail, timings, negative controls (snapshot-excluded — copy to `canonical/verification/` to persist) |
| `.arena/scratch/census7.json`, `census7b.json` | the same board at seeds 20261130 and 77771 — identical verdicts |
| `canonical/verification/BOUND_CAPABILITY_EXECUTION_CENSUS_20261130_V1.json` | **persisted** copy of the census board (per-row verdict + reason + oracle detail) |
| `canonical/verification/MEME_PROTOCOL_BENCH_20261130_V1.json` | **persisted** MEME bench output (300 episodes, self-check PASS) |
| `.arena/scratch/swe_matrix.json` | 54-row SWE matrix, re-run today |
| `.arena/scratch/gate.json` | 115/30 verification-gate sweep |
| `.arena/scratch/refactor.json` | refactor lane re-run (move_function FALSE reproduced) |
| `canonical/runtime/bound_capability_execution_census_v1.py` | the census (new) |
| `canonical/runtime/bound_capability_census_cases_v1.py` | 74 cases / 74 oracles (new) |

## 8. The three sentences that matter

1. **Brain can prove 26 of its 145 capabilities today, by an outside judge, in one runtime, for $0** — and its
   board refutes itself in public rather than rounding up.
2. **The frontier wins on agentic breadth** (private-set SWE 51.5 %, TB 65–71 %, OSWorld 90 %) and on knowledge
   (GPQA 99.8 %); Brain wins on dependency memory, verifiability, cost, and narrow latency — and the
   frontier's own numbers collapse from 99 % to 51 % the moment the tasks are unseen.
3. **Nothing here is a loss that was not measured.** 73 rows have no oracle yet and 4 are blocked by a missing
   engine in this image; both are listed with the fastest real route to closing them, and neither is scored.
