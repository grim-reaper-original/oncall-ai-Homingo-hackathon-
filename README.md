# oncall: an AI on-call engineer

Homingo Hackathon Edition 01 · Track: Automation · Statement **B3. The AI on-call engineer**

When software breaks at 3 AM, a person wakes up, reads logs, traces the cause and ships a fix. `oncall` takes over the first part of that loop:
it **tails the log**, **triages** the errors, names a **root cause**, and **proposes a sandbox-verified fix**: the regression test must fail on the unfixed code and pass with the fix, in a throwaway copy. The fix is applied to your repo only with `--apply`.

```
python -m oncall investigate incidents/06_pool_exhausted
```
Real output of the no-LLM baseline (`--backend baseline`) on that incident. The LLM backend continues from the same point with a diagnosis, a patch and a verify step:
```
[triage] 63 log events, 2 error/warning clusters
[triage] top cluster: ERROR x13 :: svc.db.PoolExhausted: pool exhausted (N/N in use)
[triage] traceback suspect: src/svc/db.py
[repro]  regression test FAILS as expected (incident reproduced)
[diagnose] attempt 1 via baseline
[diagnose] root cause: (baseline: localisation only, no diagnosis)
[patch]  no fix proposed
```
Note the suspect is `db.py`, which is a symptom; the true cause is in `repo.py`.

## How it works

1. **Triage** (`oncall/logparse.py`): parse the log, normalise messages into signatures, cluster, rank by severity then count. Warning noise (slow queries, cache pressure) is ranked below real errors.
2. **Context**: error clusters, the latest deploy diff (`changes.diff`), service source, and the failing regression test.
3. **Diagnose** (`oncall/agent.py`, `oncall/llm.py`): the LLM returns a root cause plus search/replace edits. An edit is rejected unless its resolved path is inside the project's `src/` (no `..`, no symlinks; tests, logs and `meta.json` are never editable) and its search text matches exactly once.
4. **Prove** (`oncall/sandbox.py`): the regression test must fail on the unfixed code; if it does not, the run stops and the report says *not reproduced*. Edits are applied to a throwaway copy and the test must then pass. If it still fails, the test output is fed back for up to 3 attempts.
5. **Report** (`oncall/report.py`): incident write-up with impact, root cause, diff and evidence.

`oncall watch` tails a log and starts an investigation when one error signature repeats.

## Benchmark

`incidents/` holds 8 synthetic incidents. Each is a small service with a noisy log (red herrings included), a deploy diff, a visible regression test that reproduces the incident, and **regression guards**: extra tests in the incident's `hidden/` directory that the agent never sees.
Bugs, one per incident: a percentage used as a fraction, an average over an empty window, a missing optional field, a timeout constant in the wrong units, off-by-one pagination, a connection leak on error, naive vs aware datetimes, and an env var read as a string.
In `06_pool_exhausted` the traceback ends in `db.py`, but the bug is in `repo.py`.

Scored on:
- **localised**: named the true root-cause file;
- **verified**: the regression test failed before the fix and passes after it (an incident that does not reproduce can never count as verified);
- **regression guards**: run on verified fixes only; they check behaviour the visible test does not cover, such as other callers and edge cases.

Rows:
- **baseline**: log triage only, no LLM; it names the deepest traceback frame in `src/`.
- **heuristic: last-deploy file**: blames the first file in the deploy diff, no LLM.
- **heuristic: rollback**: reverse-applies the deploy diff with `patch -R` in a sandbox; a diff that does not reverse-apply cleanly counts as not fixed.
- **LLM agent**: `--backend claudecode` (Claude Code print mode, no API key needed) or `--backend anthropic` (Messages API key), with all context.
- **LLM agent, no deploy diff**: the same agent with the deploy diff withheld (ablation, `--no-diff`).

```
pip install pytest
python bench.py --backend baseline             # no LLM
python bench.py --backend heuristic            # no LLM: last-deploy file and rollback
python bench.py --backend claudecode           # LLM via Claude Code print mode (`claude` on PATH or ONCALL_CLAUDE_BIN)
python bench.py --backend claudecode --no-diff # ablation: no deploy diff
# or, with an API key: export ANTHROPIC_API_KEY=... and use --backend anthropic
python bench.py --table                        # writes RESULTS.md from every results/*.json
```
`--runs N` repeats every incident N times; counts are then out of 8 x N.

All numbers are in [`RESULTS.md`](RESULTS.md), generated from `results/*.json`.

## Results

The no-LLM rows are deterministic and ran once (out of 8). Each LLM row ran every incident 3 times (out of 24). Full per-incident, per-run tables are in [`RESULTS.md`](RESULTS.md), generated from `results/*.json`:

| Approach | Localised | Verified fix | Regression guards pass |
|---|---|---|---|
| Log triage only (no LLM) | 6/8 | 0/8 | 0/8 |
| Blame the last-deploy file (no LLM) | 7/8 | 0/8 | 0/8 |
| Roll back the last deploy (no LLM) | n/a | 2/8 | 2/8 |
| LLM agent, with deploy diff (claude-opus-5-5), 3 runs | 24/24 | 24/24 | 21/24 |
| LLM agent, no deploy diff (claude-opus-5-5), 3 runs | 24/24 | 24/24 | 23/24 |

- **How the LLM rows were run:** `--backend claudecode`, i.e. Claude Code print mode (`claude -p --output-format json`, Claude Code 2.1.337) on a Claude subscription login, with no tools, no MCP servers, no settings and an empty working directory, so the model can only return the JSON reply. Model: `claude-opus-5-5` (Claude Code's default). Claude Code also made small auxiliary calls with `claude-haiku-5-5`; those are not the answers and are not counted below.
- **Measured wall-clock time** of one full 3-run benchmark: 99 s with the deploy diff, 96 s without it. Tokens of the answering model: 87,765 in / 7,703 out with the diff, 84,412 in / 7,272 out without it.
- **Fixes that were verified but failed a regression guard:** with the deploy diff, 02_empty_window_zero_div in 3 of 3 runs; without it, 02_empty_window_zero_div in 1 of 3 runs.
- **Why incident 02 failed its guard** (from the sandbox copies of these runs): every failing fix changed only `window_report` to return `0.0` for an empty window. That passes the visible test, but `p_avg([])` still raises `ZeroDivisionError`, and the guard `test_empty_average_is_zero` requires `p_avg([]) == 0.0`. The fixes that passed guarded `p_avg` itself. The guard encodes a design choice (fix the helper, not only its caller) that the agent was never told.
- The `anthropic` backend (Messages API key) produced no results here: no API key was available.

## Benchmark limits

- The incidents are synthetic and small: each service has one or two modules besides `server.py`. They are a smoke test, not a claim about real production systems.
- The visible regression tests describe the expected behaviour (for example `test_coupon_is_optional`), which a real 3 AM incident would not come with.
- The deploy diff names the root-cause file in 7 of 8 incidents (the *last-deploy file* row measures this), and reversing it fixes 2 of 8 (the *rollback* row). That is why the no-diff ablation and the heuristic rows exist: the LLM result should be read against them.
- The regression guards already pass on the unfixed code in 5 of 8 incidents (03, 04, 06, 07, 08); there they only detect fixes that break other behaviour. In 01, 02 and 05 they also fail on the unfixed code, so they also check how the bug was fixed, which in 02 is a design choice (see Results).
- The LLM localised and verified every incident in every run, with and without the deploy diff (24/24 and 24/24 verified). For this model the benchmark is saturated on those two measures; only the regression guards separate the runs, and only on incident 02. Harder incidents are needed to tell agents apart.
- In `06_pool_exhausted` the log also contains earlier SQL-error tracebacks through `repo.py`, so the right file is visible in the log even though the final traceback points at `db.py`.
- 3 runs per LLM row is a small sample of run-to-run variation.

## Tests

`python -m pytest tests` checks the harness: every incident's visible test fails on the buggy code; a hand-written reference fix passes the visible test and the regression guards; edits outside `src/` (including `..` and symlinks) are rejected; an incident that does not reproduce is never verified; the no-diff ablation withholds the diff. The reference fixes (`tests/oracle_fixes.json`) only validate the harness and are never reported as results.

## Who would use it

- **Buyer:** small SaaS teams with no dedicated SRE, where the developers who wrote the code are also the ones on call.
- **Built today:** a CLI that tails the log, triages it, and proposes a sandbox-verified fix; it is applied only with `--apply`.
- **Next step (not built yet):** a GitHub Action or webhook that runs when an alert fires and opens a pull request containing the verified diff and the incident report, so the on-call engineer reviews a PR instead of starting from raw logs.

## Honest limits

- It reads logs, a diff and source. Metrics, traces and multi-service causality are next.
- Fixes are proposals verified against a regression test, so they are only as good as that test.

## Layout

`oncall/` agent · `incidents/` benchmark · `bench.py` scoring · `deck/build_deck.py` pitch deck from results · `DEMO_SCRIPT.md` video outline
