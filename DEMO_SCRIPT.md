# 90-second demo video script

Screen-record a terminal. Needs `export ANTHROPIC_API_KEY=...`.

1. (10s) "At 3 AM a person reads logs and traces the cause. This does it for them." Show `incidents/06_pool_exhausted/logs/app.log`: PoolExhausted traceback ends in `db.py`.
2. (30s) Run: `python -m oncall investigate incidents/06_pool_exhausted`
   Narrate the live steps: triage, reproduce (test fails), diagnose, verify (test passes). Point out the root cause is `repo.py`, not the file in the traceback.
3. (15s) Show the printed diff and the incident report.
4. (20s) `python bench.py --table` and show `RESULTS.md`: baseline vs LLM, plus the hidden-tests column.
5. (15s) Optional: `python -m oncall watch incidents/03_missing_coupon_keyerror --once --backend baseline` to show detection when one error repeats.
