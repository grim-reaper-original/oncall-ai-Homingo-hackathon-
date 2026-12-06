# oncall: an AI on-call engineer

Homingo Hackathon Edition 01 · Track: Automation · Statement **B3. The AI on-call engineer**

## Overview

`oncall` handles the first part of incident response. It reads a service log (or follows it with `oncall watch`), triages the errors, names a root cause and proposes a fix, which it verifies in a throwaway copy of the project. The fix is written to the repository only with `--apply`.

It is aimed at small SaaS teams with no dedicated SRE, where the developers who wrote the code are also on call. Opening the verified fix as a pull request when an alert fires is not built.

## Usage

```
python -m oncall investigate incidents/06_pool_exhausted
```
Output of a fresh run without the deploy diff (`ONCALL_NO_DIFF=1 python -m oncall investigate incidents/06_pool_exhausted --backend cli`):
````
[triage] 63 log events, 2 error/warning clusters
[triage] top cluster: ERROR x13 :: svc.db.PoolExhausted: pool exhausted (N/N in use)
[triage] traceback suspect: src/svc/db.py
[repro]  regression test FAILS as expected (incident reproduced)
[diagnose] attempt 1 via cli
[diagnose] root cause: run_query in src/svc/repo.py acquires a pooled connection but only releases it on the success path; when execute() raises (e.g. the 'syntax error near BAD' queries), pool.release() is skipped and the connection leaks. After 5 failed queries the pool is permanently at 5/5 and every later /orders request fails with PoolExhausted (503).
[verify] regression test PASSES

# Incident report: 06_pool_exhausted

**Status:** VERIFIED: regression test fails before the fix and passes after  
**Confidence:** 96%  
**Attempts:** 1  **Time:** 4.42s  **Backend:** cli

## Impact
- Dominant error: `svc.db.PoolExhausted: pool exhausted (N/N in use)` x13 (traceback points at `src/svc/db.py`)

## Root cause
run_query in src/svc/repo.py acquires a pooled connection but only releases it on the success path; when execute() raises (e.g. the 'syntax error near BAD' queries), pool.release() is skipped and the connection leaks. After 5 failed queries the pool is permanently at 5/5 and every later /orders request fails with PoolExhausted (503).

## Fix
```diff
--- a/src/svc/repo.py
+++ b/src/svc/repo.py
@@ -9,6 +9,7 @@
 
 def run_query(pool: Pool, sql: str):
     conn = pool.acquire()
-    result = execute(conn, sql)
-    pool.release(conn)
-    return result
+    try:
+        return execute(conn, sql)
+    finally:
+        pool.release(conn)
```

## Evidence
- Reproduced before fix: yes
- After fix: `1 passed in 0.00s`
````
The suspect `db.py` is where the symptom appears; the bug is in `repo.py`.

`oncall watch` tails a log and starts an investigation when one error signature repeats.

## How it works

1. **Triage.** `oncall/logparse.py` normalises log messages into signatures, clusters them and ranks them by severity, then count.
2. **Context.** The agent receives the error clusters, the deploy diff (`changes.diff`), the service source and the failing regression test.
3. **Diagnose.** The LLM (`oncall/agent.py`, `oncall/llm.py`) returns a root cause and search/replace edits. An edit is rejected unless its resolved path is inside `src/`, with no `..` or symlinks, and its search text matches exactly once. Tests, logs and `meta.json` are never editable.
4. **Prove.** `oncall/sandbox.py` requires the regression test to fail on the unfixed code, or the run stops as *not reproduced*. The edits go into a throwaway copy, where the test must pass; failures are fed back for up to 3 attempts.
5. **Report.** `oncall/report.py` writes the impact, root cause, diff and evidence.

## Benchmark

`incidents/` holds 8 synthetic incidents. Each is a small service with a noisy log, a deploy diff, a visible regression test that reproduces the incident, and **regression guards**: extra tests in `hidden/` that the agent never sees. The bugs are a percentage used as a fraction, an average over an empty window, a missing optional field, a timeout constant in the wrong units, off-by-one pagination, a connection leak on error, naive vs aware datetimes, and an env var read as a string.

Metrics:
- **localised**: named the true root-cause file;
- **verified**: the regression test failed before the fix and passes after it (an incident that does not reproduce can never count as verified);
- **regression guards**: run on verified fixes only; they check behaviour the visible test does not cover, such as other callers and edge cases.

Rows:
- **baseline**: log triage only; names the deepest traceback frame in `src/`.
- **heuristic: last-deploy file**: blames the first file in the deploy diff.
- **heuristic: rollback**: reverse-applies the deploy diff with `patch -R` in a sandbox; a diff that does not reverse-apply cleanly counts as not fixed.
- **LLM agent**: `--backend cli` (an LLM command-line agent in non-interactive print mode, no API key needed) or `--backend anthropic` (Messages API key), with all context.
- **LLM agent, no deploy diff**: the same agent with the deploy diff withheld (ablation, `--no-diff`).

```
pip install pytest
python bench.py --backend baseline             # no LLM
python bench.py --backend heuristic            # no LLM: last-deploy file and rollback
python bench.py --backend cli                  # LLM via a command-line agent (binary on PATH or ONCALL_LLM_BIN)
python bench.py --backend cli --no-diff        # ablation: no deploy diff
# or, with an API key: export ANTHROPIC_API_KEY=... and use --backend anthropic
python bench.py --table                        # writes RESULTS.md from every results/*.json
```
`--runs N` repeats every incident N times; counts are then out of 8 x N.

## Results

The no-LLM rows are deterministic and ran once (out of 8). Each LLM row ran every incident 3 times (out of 24). Per-run tables are in [`RESULTS.md`](RESULTS.md), generated from `results/*.json`.

| Approach | Localised | Verified fix | Regression guards pass |
|---|---|---|---|
| Log triage only (no LLM) | 6/8 | 0/8 | 0/8 |
| Blame the last-deploy file (no LLM) | 7/8 | 0/8 | 0/8 |
| Roll back the last deploy (no LLM) | n/a | 2/8 | 2/8 |
| LLM agent, with deploy diff (claude-opus-5-5), 3 runs | 24/24 | 24/24 | 21/24 |
| LLM agent, no deploy diff (claude-opus-5-5), 3 runs | 24/24 | 24/24 | 23/24 |

The LLM rows used an LLM command-line agent in non-interactive JSON print mode on a subscription login, run from an empty directory with no tools or extensions. The answering model was `claude-opus-5-5`; the agent's auxiliary calls to a smaller model are not counted. The `anthropic` backend produced no results: no API key was available. A full 3-run benchmark took 99 s with the deploy diff and 96 s without; the answering model used 87,765 in / 7,703 out tokens with the diff and 84,412 in / 7,272 out without it.

All guard failures were on 02_empty_window_zero_div: 3 of 3 runs with the diff, 1 of 3 without. The sandbox copies show that each failing fix changed only `window_report` to return `0.0` for an empty window, so `p_avg([])` still raises `ZeroDivisionError`, while the guard `test_empty_average_is_zero` requires `p_avg([]) == 0.0`. Passing fixes guarded `p_avg` itself. The guard encodes a design choice the agent was never told.

## Limitations

- The incidents are synthetic and small (one or two modules besides `server.py`) and say nothing about production systems.
- The visible regression tests describe the expected behaviour (for example `test_coupon_is_optional`); a real incident has no such test.
- The deploy diff names the root-cause file in 7 of 8 incidents, and reversing it fixes 2 of 8, so the LLM rows should be read against the heuristic and no-diff rows.
- The regression guards already pass on the unfixed code in 5 of 8 incidents (03, 04, 06, 07, 08), where they only catch fixes that break other behaviour. In 01, 02 and 05 they also check how the bug was fixed.
- One model was tested, and it saturates localisation and verification. Harder incidents are needed to compare agents.
- The `06_pool_exhausted` log also holds earlier SQL-error tracebacks through `repo.py`, so the right file is visible despite the final traceback.
- 3 runs per LLM row is a small sample.
- Inputs are logs, a diff and source code; metrics, traces and multi-service causality are not covered.
- A fix is only as good as the regression test that verifies it.

## Tests

`python -m pytest tests` checks that every visible test fails on the buggy code, that reference fixes pass the visible test and the guards, that edits outside `src/` (including `..` and symlinks) are rejected, that an unreproduced incident is never verified, and that the no-diff ablation withholds the diff. The reference fixes (`tests/oracle_fixes.json`) only validate the harness and are never reported as results.

## Repository layout

- `oncall/`: the agent
- `incidents/`: benchmark incidents
- `bench.py`: scoring
- `deck/build_deck.py`: pitch deck built from the results
- `DEMO_SCRIPT.md`: demo video shot list
