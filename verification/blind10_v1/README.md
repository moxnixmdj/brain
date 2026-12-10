# BLIND-10 v1 (FROZEN 2026-12-10, Phase 13a)

Brand-new unseen tasks outside all design examples. Each scored 0/1 by execution
(harness-side oracles), never by solver self-report. Solver sees structured inputs only.

RULE: this split is now CONTAMINATED for future claims (solvers were tuned against it).
Any future "blind" claim must mint a NEW split (v2+) with new tasks. This file exists to
freeze what was measured and prevent retro-editing, not to serve as training data.

- `blind10_v1.py` — frozen harness (v1a/v1b corrections documented inline: B5 set -e,
  B6 solvable layout, B7 id+bbox, B2 winner-key; all harness-side, pre-fix-baseline kept honest)
- `results_20261210_phase13a.json` — post-fix results (9/10; B1 FAIL)
- `results_20261210_phase13b.json` — post-13b results (10/10; B1 fixed in helpers.py via
  obligation-directed pool ranking; zero other movement)

Baseline pre-fix (same harness modulo documented v1a/v1b input corrections): 2/10.
All runs: producer-run sandbox, `model_calls: 0`, `spend_usd: 0`. Not independent verification.
