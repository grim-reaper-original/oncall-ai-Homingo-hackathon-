# Benchmark results

8 synthetic incidents. *Localised* = named the true root-cause file. *Verified* = the regression test failed before the fix and passes after it. *Regression guards* = extra tests the agent never sees, run on verified fixes only; they check behaviour the visible test does not cover (other callers, edge cases). With `--runs N` the counts are out of 8 x N. *n/a* = the row does not measure this.

| Backend | Localised | Verified fix | Regression guards pass | Avg time per incident (s) | Avg tokens |
|---|---|---|---|---|---|
| baseline | 6/8 | 0/8 | 0/8 | 0.2 | 0 |
| heuristic: last-deploy file | 7/8 | 0/8 | 0/8 | 0.2 | 0 |
| heuristic: rollback | n/a | 2/8 | 2/8 | 0.2 | 0 |
| claudecode (claude-opus-5-5) | 24/24 | 24/24 | 21/24 | 4.0 | 3977 |
| claudecode (claude-opus-5-5) (no deploy diff) | 24/24 | 24/24 | 23/24 | 3.8 | 3820 |

Wall-clock time of one full benchmark run: baseline: 1 s; heuristic: last-deploy file: 1 s; heuristic: rollback: 2 s; claudecode (claude-opus-5-5): 99 s; claudecode (claude-opus-5-5) (no deploy diff): 96 s.

## Per incident

### baseline

| Incident | Run | Localised | Verified | Regression guards | Attempts | Note |
|---|---|---|---|---|---|---|
| 01_negative_totals | 1 | yes | no | no | 1 |  |
| 02_empty_window_zero_div | 1 | yes | no | no | 1 |  |
| 03_missing_coupon_keyerror | 1 | yes | no | no | 1 |  |
| 04_inventory_timeout_units | 1 | no | no | no | 1 |  |
| 05_last_page_missing | 1 | yes | no | no | 1 |  |
| 06_pool_exhausted | 1 | no | no | no | 1 |  |
| 07_naive_aware_datetime | 1 | yes | no | no | 1 |  |
| 08_max_workers_env | 1 | yes | no | no | 1 |  |

### heuristic: last-deploy file

| Incident | Run | Localised | Verified | Regression guards | Attempts | Note |
|---|---|---|---|---|---|---|
| 01_negative_totals | 1 | yes | no | no | 0 |  |
| 02_empty_window_zero_div | 1 | yes | no | no | 0 |  |
| 03_missing_coupon_keyerror | 1 | yes | no | no | 0 |  |
| 04_inventory_timeout_units | 1 | yes | no | no | 0 |  |
| 05_last_page_missing | 1 | yes | no | no | 0 |  |
| 06_pool_exhausted | 1 | yes | no | no | 0 |  |
| 07_naive_aware_datetime | 1 | yes | no | no | 0 |  |
| 08_max_workers_env | 1 | no | no | no | 0 |  |

### heuristic: rollback

| Incident | Run | Localised | Verified | Regression guards | Attempts | Note |
|---|---|---|---|---|---|---|
| 01_negative_totals | 1 | n/a | no | no | 0 | diff does not reverse-apply cleanly |
| 02_empty_window_zero_div | 1 | n/a | no | no | 0 | diff does not reverse-apply cleanly |
| 03_missing_coupon_keyerror | 1 | n/a | no | no | 0 | diff does not reverse-apply cleanly |
| 04_inventory_timeout_units | 1 | n/a | no | no | 0 | diff does not reverse-apply cleanly |
| 05_last_page_missing | 1 | n/a | yes | yes | 0 |  |
| 06_pool_exhausted | 1 | n/a | yes | yes | 0 |  |
| 07_naive_aware_datetime | 1 | n/a | no | no | 0 | diff does not reverse-apply cleanly |
| 08_max_workers_env | 1 | n/a | no | no | 0 | diff does not reverse-apply cleanly |

### claudecode (claude-opus-5-5)

| Incident | Run | Localised | Verified | Regression guards | Attempts | Note |
|---|---|---|---|---|---|---|
| 01_negative_totals | 1 | yes | yes | yes | 1 |  |
| 02_empty_window_zero_div | 1 | yes | yes | no | 1 |  |
| 03_missing_coupon_keyerror | 1 | yes | yes | yes | 1 |  |
| 04_inventory_timeout_units | 1 | yes | yes | yes | 1 |  |
| 05_last_page_missing | 1 | yes | yes | yes | 1 |  |
| 06_pool_exhausted | 1 | yes | yes | yes | 1 |  |
| 07_naive_aware_datetime | 1 | yes | yes | yes | 1 |  |
| 08_max_workers_env | 1 | yes | yes | yes | 1 |  |
| 01_negative_totals | 2 | yes | yes | yes | 1 |  |
| 02_empty_window_zero_div | 2 | yes | yes | no | 1 |  |
| 03_missing_coupon_keyerror | 2 | yes | yes | yes | 1 |  |
| 04_inventory_timeout_units | 2 | yes | yes | yes | 1 |  |
| 05_last_page_missing | 2 | yes | yes | yes | 1 |  |
| 06_pool_exhausted | 2 | yes | yes | yes | 1 |  |
| 07_naive_aware_datetime | 2 | yes | yes | yes | 1 |  |
| 08_max_workers_env | 2 | yes | yes | yes | 1 |  |
| 01_negative_totals | 3 | yes | yes | yes | 1 |  |
| 02_empty_window_zero_div | 3 | yes | yes | no | 1 |  |
| 03_missing_coupon_keyerror | 3 | yes | yes | yes | 1 |  |
| 04_inventory_timeout_units | 3 | yes | yes | yes | 1 |  |
| 05_last_page_missing | 3 | yes | yes | yes | 1 |  |
| 06_pool_exhausted | 3 | yes | yes | yes | 1 |  |
| 07_naive_aware_datetime | 3 | yes | yes | yes | 1 |  |
| 08_max_workers_env | 3 | yes | yes | yes | 1 |  |

### claudecode (claude-opus-5-5) (no deploy diff)

| Incident | Run | Localised | Verified | Regression guards | Attempts | Note |
|---|---|---|---|---|---|---|
| 01_negative_totals | 1 | yes | yes | yes | 1 |  |
| 02_empty_window_zero_div | 1 | yes | yes | yes | 1 |  |
| 03_missing_coupon_keyerror | 1 | yes | yes | yes | 1 |  |
| 04_inventory_timeout_units | 1 | yes | yes | yes | 1 |  |
| 05_last_page_missing | 1 | yes | yes | yes | 1 |  |
| 06_pool_exhausted | 1 | yes | yes | yes | 1 |  |
| 07_naive_aware_datetime | 1 | yes | yes | yes | 1 |  |
| 08_max_workers_env | 1 | yes | yes | yes | 1 |  |
| 01_negative_totals | 2 | yes | yes | yes | 1 |  |
| 02_empty_window_zero_div | 2 | yes | yes | yes | 1 |  |
| 03_missing_coupon_keyerror | 2 | yes | yes | yes | 1 |  |
| 04_inventory_timeout_units | 2 | yes | yes | yes | 1 |  |
| 05_last_page_missing | 2 | yes | yes | yes | 1 |  |
| 06_pool_exhausted | 2 | yes | yes | yes | 1 |  |
| 07_naive_aware_datetime | 2 | yes | yes | yes | 1 |  |
| 08_max_workers_env | 2 | yes | yes | yes | 1 |  |
| 01_negative_totals | 3 | yes | yes | yes | 1 |  |
| 02_empty_window_zero_div | 3 | yes | yes | no | 1 |  |
| 03_missing_coupon_keyerror | 3 | yes | yes | yes | 1 |  |
| 04_inventory_timeout_units | 3 | yes | yes | yes | 1 |  |
| 05_last_page_missing | 3 | yes | yes | yes | 1 |  |
| 06_pool_exhausted | 3 | yes | yes | yes | 1 |  |
| 07_naive_aware_datetime | 3 | yes | yes | yes | 1 |  |
| 08_max_workers_env | 3 | yes | yes | yes | 1 |  |

