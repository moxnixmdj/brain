# Three-Factor Frontier Gate — fresh live measurement

Measured 2026-12-03T15:46:48 UTC.  Every number below was produced by running the LIVE solver
against tasks that exist in this repository during this run.  No stale saved
receipt contributed to any figure.

Formula: `P_real(pass) = P(x in G) * P(found | x in G, T_max) * P(sound | found)`

| Family | n | Coverage P(x in G) | Reachability P(found) | Soundness P(sound) | P_real | Wilson 95% | median wall |
|---|---|---|---|---|---|---|---|
| B | 8 | 0.50 | 0.50 | 0.12 | **0.12** | [0.02, 0.47] | 5.4s |

Frontier reference band (read 2026-12-03, sources in the Phase 13 plan doc):

```json
{
 "swe_bench_verified_bash_only_maintainer_run": 0.768,
 "swe_bench_verified_vals_harness_saturated": 0.97,
 "swe_bench_pro_top": 0.812,
 "swe_bench_illusion_localization_out_of_distribution": 0.53,
 "terminal_bench_2_1_top_verified": 0.847,
 "osworld_verified_top": 0.861,
 "arc_agi_2_top": 0.958
}
```

## Per-task records

- **B/B1_clamp_upper_missing** p_real=0 cov=1 reach=1 sound=0 wall=5.5s status=PASS__VERIFIED_REPAIR_APPLIED_AND_VERIFIED_IN_PLACE audit_rc=1
- **B/B2_ceil_bisect_side** p_real=0 cov=1 reach=1 sound=0 wall=1.5s status=PASS__VERIFIED_REPAIR_APPLIED_AND_VERIFIED_IN_PLACE audit_rc=1
- **B/B3_nth_off_by_one** p_real=1 cov=1 reach=1 sound=1 wall=6.7s status=PASS__VERIFIED_REPAIR_APPLIED_AND_VERIFIED_IN_PLACE audit_rc=0
- **B/B4_quantify_counts_all** p_real=0 cov=0 reach=0 sound=0 wall=4.8s status=OPEN__NO_VERIFIED_REPAIR_IN_BOUNDED_SEARCH audit_rc=1
- **B/B5_grouper_fill_drops_tail** p_real=0 cov=0 reach=0 sound=0 wall=9.2s status=OPEN__NO_VERIFIED_REPAIR_IN_BOUNDED_SEARCH audit_rc=1
- **B/B6_all_equal_ignores_key** p_real=0 cov=0 reach=0 sound=0 wall=5.0s status=OPEN__NO_VERIFIED_REPAIR_IN_BOUNDED_SEARCH audit_rc=1
- **B/B7_base64_wrong_alphabet** p_real=0 cov=1 reach=1 sound=0 wall=5.3s status=PASS__VERIFIED_REPAIR_APPLIED_AND_VERIFIED_IN_PLACE audit_rc=1
- **B/B8_bits_hex_width** p_real=0 cov=0 reach=0 sound=0 wall=10.4s status=OPEN__NO_VERIFIED_REPAIR_IN_BOUNDED_SEARCH audit_rc=1

## Honesty notes

- H is the SWE-bench-Verified task class (real upstream Python bug, upstream tests);
  n=4 is far too small for a parity claim — the Wilson interval is reported, not hidden.
- RT/RC/B are upstream-derived and authored blind faults with HIDDEN audits the solver
  never sees; soundness is re-verified in a fresh subprocess per task.
- A task counts in the denominator even when the solver crashes: failures are never
  dropped.
- Benchmarks measure; they are not designed against.  This gate exists to tell the
  plan the truth before any code is written.
