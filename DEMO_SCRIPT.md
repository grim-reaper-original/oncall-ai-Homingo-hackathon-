# 90-second demo video script

Screen-record a terminal with a large font. Needs `export ANTHROPIC_API_KEY=...`.

**Before recording:** run the benchmarks and `python bench.py --table`. Then pick the incident-06 command:
- If incident 06 is verified in `results/anthropic-nodiff.json` (`"verified": true` in the `06_pool_exhausted` row), use the no-diff run, so the root cause is found without the deploy diff:
  `ONCALL_NO_DIFF=1 python -m oncall investigate incidents/06_pool_exhausted`
- Otherwise use the normal run:
  `python -m oncall investigate incidents/06_pool_exhausted`

Do a dry run of the chosen command first, so you know what the output looks like.

1. **0-10s:** "When a service breaks at 3 AM, someone has to read the logs and trace the cause." Show `incidents/06_pool_exhausted/logs/app.log`, scrolled to a PoolExhausted traceback that ends in `db.py`.
2. **10-50s:** Run the chosen command live. Pause on:
   - `[repro]`: the regression test FAILS, so the incident is reproduced (red);
   - `[diagnose] root cause`: it names `repo.py`, not the `db.py` from the traceback. Say this only if it does;
   - `[verify]`: the regression test PASSES (green).
3. **50-65s:** Scroll the printed incident report: the diff, and the evidence lines (reproduced before the fix, passing after it).
4. **65-85s:** Show the pre-generated `RESULTS.md` (do not run the benchmark live). Walk the rows: log triage, last-deploy file, rollback, LLM with the deploy diff, LLM without it, and the regression-guards column.
5. **85-90s:** "oncall tails the log and proposes a sandbox-verified fix; next, it opens that fix as a pull request when an alert fires."
