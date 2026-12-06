# 90-second demo video script

Screen-record a terminal with a large font. The LLM runs through your Claude Code login (no API key):
`export ONCALL_CLAUDE_BIN=~/.vscode/extensions/anthropic.claude-code-2.1.337-linux-x64/resources/native-binary/claude`
(or put `claude` on your PATH).

**Command for incident 06:** the no-diff benchmark run verified incident 06 (`results/claudecode-nodiff.json`), so record the no-diff run, where the root cause is found without the deploy diff:
`ONCALL_NO_DIFF=1 python -m oncall investigate incidents/06_pool_exhausted --backend claudecode`

Do a dry run first so you know what the output looks like. Each live run is a fresh model call; if the take differs from the benchmark, say so or re-record.

1. **0-10s:** "When a service breaks at 3 AM, someone has to read the logs and trace the cause." Show `incidents/06_pool_exhausted/logs/app.log`, scrolled to a PoolExhausted traceback that ends in `db.py`.
2. **10-50s:** Run the chosen command live. Pause on:
   - `[repro]`: the regression test FAILS, so the incident is reproduced (red);
   - `[diagnose] root cause`: it names `repo.py`, not the `db.py` from the traceback. Say this only if it does;
   - `[verify]`: the regression test PASSES (green).
3. **50-65s:** Scroll the printed incident report: the diff, and the evidence lines (reproduced before the fix, passing after it).
4. **65-85s:** Show the pre-generated `RESULTS.md` (do not run the benchmark live). Walk the rows: log triage, last-deploy file, rollback, LLM with the deploy diff, LLM without it, and the regression-guards column.
5. **85-90s:** "oncall tails the log and proposes a sandbox-verified fix; next, it opens that fix as a pull request when an alert fires."
