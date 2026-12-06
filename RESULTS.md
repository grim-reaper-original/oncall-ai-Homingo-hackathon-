# Benchmark results

8 injected production incidents. *Localised* = named the true root-cause file. *Verified* = regression test goes red to green. *Hidden* = extra edge-case tests the agent never saw (guards against overfitting the visible test).

| Backend | Localised | Verified fix | Hidden tests pass | Avg time (s) | Avg tokens |
|---|---|---|---|---|---|
| baseline | 6/8 | 0/8 | 0/8 | 0.3 | 0 |

## Per incident

### baseline

| Incident | Localised | Verified | Hidden | Attempts |
|---|---|---|---|---|
| 01_negative_totals | yes | no | no | 1 |
| 02_empty_window_zero_div | yes | no | no | 1 |
| 03_missing_coupon_keyerror | yes | no | no | 1 |
| 04_inventory_timeout_units | no | no | no | 1 |
| 05_last_page_missing | yes | no | no | 1 |
| 06_pool_exhausted | no | no | no | 1 |
| 07_naive_aware_datetime | yes | no | no | 1 |
| 08_max_workers_env | yes | no | no | 1 |

