# Demo video shot list (90 seconds)

Terminal screen recording with a large font. The LLM runs through a Claude Code login, with no API key:
`export ONCALL_CLAUDE_BIN=~/.vscode/extensions/anthropic.claude-code-2.1.337-linux-x64/resources/native-binary/claude`
(or `claude` on PATH).

**Command for incident 06.** The no-diff benchmark run verified incident 06 (`results/claudecode-nodiff.json`), so the recording uses the no-diff run, where the root cause is found without the deploy diff:
`ONCALL_NO_DIFF=1 python -m oncall investigate incidents/06_pool_exhausted --backend claudecode`

Each live run is a fresh model call. A dry run comes before recording. If the recorded take differs from the benchmark, the video states the difference or the take is re-recorded.

1. **0-10s.** Title card: oncall, an AI on-call engineer. Then `incidents/06_pool_exhausted/logs/app.log`, scrolled to a PoolExhausted traceback that ends in `db.py`.
2. **10-50s.** The command above, run live. Pauses on:
   - `[repro]`: the regression test FAILS and the incident is reproduced (red);
   - `[diagnose] root cause`: it names `repo.py`, not the `db.py` from the traceback. This pause is kept only if the output names `repo.py`;
   - `[verify]`: the regression test PASSES (green).
3. **50-65s.** The printed incident report, scrolled: the diff and the evidence lines (reproduced before the fix, passing after it).
4. **65-85s.** The pre-generated `RESULTS.md`; the benchmark is not run live. Rows in order: log triage, last-deploy file, rollback, LLM with the deploy diff, LLM without it, then the regression-guards column.
5. **85-90s.** End card: "oncall tails the log and proposes a sandbox-verified fix. Next step, not built: opening the fix as a pull request when an alert fires."
