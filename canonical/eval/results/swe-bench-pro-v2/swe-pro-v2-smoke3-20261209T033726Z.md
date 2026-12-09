# SWE-bench Pro V2 (smoke: 3 qutebrowser HARD-51 tasks) — engine eval (measured run)

- upstream/eval commit recorded by CI: `bf39de46e2d0eff366092c04dfc1dd92f558a073`
- Resolve decisions come from each task's own verifier inside the official container image.
- `nop` must resolve 0/N and `oracle` must resolve N/N or the causal number is not interpretable.

- Measured under: `engine_timeout_s=900`, `eval_commit=bf39de46e2d0eff366092c04dfc1dd92f558a073`, `n_shards=3`
| arm | resolved | tasks | resolve % | model calls | cost USD | trial wall s (total) | engine s (total) | missing trials |
|---|---|---|---|---|---|---|---|---|
| causal | 0 | 3 | 0.0 | 0 | 0.0 | 1820.78 | 754.878 | 0 |
| nop | 0 | 3 | 0.0 | 0 | 0.0 | 151.18 | None | 0 |
| oracle | 3 | 3 | 100.0 | 0 | 0.0 | 151.59 | None | 0 |

## Harness gates

- `oracle_gate_pass`: **PASS**
- `nop_gate_pass`: **PASS**

## Shard diagnostics (harness truth: did harbor even start trials?)

| artifact | harbor exit | log lines kept | last line |
|---|---|---|---|
| `causal-s0.meta.json` | 0 | 28 | `` |
| `causal-s1.meta.json` | 0 | 28 | `` |
| `causal-s2.meta.json` | 0 | 36 | `  self._context.run(self._callback, *self._args)` |
| `nop-s0.meta.json` | 0 | 27 | `` |
| `nop-s1.meta.json` | 0 | 27 | `` |
| `nop-s2.meta.json` | 0 | 27 | `` |
| `oracle-s0.meta.json` | 0 | 28 | `` |
| `oracle-s1.meta.json` | 0 | 28 | `` |
| `oracle-s2.meta.json` | 0 | 28 | `` |

## Per-task (causal arm)

| task | reward | resolved | agent status | engine status | engine pass | files | harness error |
|---|---|---|---|---|---|---|---|
| `instance_qutebrowser__qutebrowser-3e21c8214a998cb1058def` | 0.0 | no | NO_EDITS | FAIL_CLOSED | False | 0 |  |
| `instance_qutebrowser__qutebrowser-c09e1439f145c66ee3af57` | 0.0 | no | NO_EDITS | FAIL_CLOSED | False | 0 |  |
| `instance_qutebrowser__qutebrowser-deeb15d6f009b3ca0c3bd5` | 0.0 | no | NO_AGENT_REPORT | None | None | 0 |  |

**1 of 3 causal trials are not attributable to the engine** (harness error, blocked upload, or no trial read). The measured rate stays 0/3 as a benchmark number — a run counts what actually ran, failures included — but the engine-attributable denominator is 2, and that is the number to quote about the engine.

### Why the trials ended the way they did (engine's own account, not ours)

`FAILED`×2.

What the engine did across the causal arm (behaviour, not a score): `NO_AGENT_REPORT`×1, `NO_EDITS`×2. Resolve rate is decided only by each task's own verifier.

