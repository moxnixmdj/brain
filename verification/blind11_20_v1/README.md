# BLIND-11-20 v1 (MINTED 2026-12-10, Phase 13b)

Fresh unseen instances in the same 10 classes as BLIND-10 (which is contaminated).
Each scored 0/1 by execution (harness-side oracles), never by solver self-report.
Solver sees structured inputs only. One oracle bug caught pre-run by independent
recomputation (B14 hidden LCS("flaw","lawn") = 3, not 2) and fixed before scoring.

RULE: this split became CONTAMINATED the moment B20 was tuned against it (hyphenated
numerals + implicit-K=1 grammar fix, same session). Any future "blind" claim must mint
a NEW split (v3+) with new tasks. This directory freezes what was measured.

- `blind11_20_v1.py` — frozen harness (xfile doubled: the 13b thesis; prose_noex deferred to v3)
- `results_20261210_phase13b.json` — post-B20-fix results (8/10; B15, B17 FAIL)

Maiden run (pre-B20-fix, same harness): 7/10 (B15, B17, B20 FAIL).
- B11 xfile_const PASS (guided, fix in calc.py, hidden OK) — 13b thesis generalizes fresh
- B12 xfile_cmp PASS (guided, fix in rules.py, hidden OK) — comparison reserves generalize
- B13/B14/B16/B18/B19 PASS (MaxStack, LCS-DP 7/7, shell, UI 3/3, memory cascade)
- B15 FAIL: group-by-computed-key outside synth grammar (None) — open, needs new mechanism
- B17 FAIL: planner unsolved in 80 steps on new geometry — open, planner gap
- B20 fixed post-maiden via class-general F-grammar (hyphen split + unit multiplier), B10 unmoved

All runs: producer-run sandbox, `model_calls: 0`, `spend_usd: 0`. Not independent verification.
