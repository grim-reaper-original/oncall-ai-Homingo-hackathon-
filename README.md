# oncall: an AI on-call engineer

Homingo Hackathon Edition 01 · Track: Automation · Statement **B3. The AI on-call engineer**

When software breaks at 3 AM, a person wakes up, reads logs, traces the cause and ships a fix. `oncall` does that loop:
it **triages** the log, **finds the root cause**, **proposes a fix as exact edits**, and **proves it worked** by turning a failing regression test green in a sandbox. Nothing touches your repo unless you pass `--apply`.

```
python -m oncall investigate incidents/06_pool_exhausted
```
Real output of the no-LLM baseline on that incident (the LLM backend continues from here with a diagnosis, a patch and a verify step):
```
[triage] 63 log events, 2 error/warning clusters
[triage] top cluster: ERROR x13 :: svc.db.PoolExhausted: pool exhausted (N/N in use)
[triage] traceback suspect: src/svc/db.py
[repro]  regression test FAILS as expected (incident reproduced)
[diagnose] attempt 1 via baseline
[patch]  no fix proposed
```
Note the suspect is `db.py`, which is a symptom; the true cause is in `repo.py`.

## How it works

1. **Triage** (`oncall/logparse.py`): parse the log, normalise messages into signatures, cluster, rank by severity then count. Warning noise (slow queries, cache pressure) is ranked below real errors.
2. **Context**: error clusters, the latest deploy diff (`changes.diff`), service source, and the failing regression test.
3. **Diagnose** (`oncall/agent.py`, `oncall/llm.py`): the LLM returns a root cause plus search/replace edits. Edits are rejected unless they touch `src/` only and the search text matches exactly once.
4. **Prove** (`oncall/sandbox.py`): edits are applied to a throwaway copy; the regression test must fail before and pass after. If it fails, the test output is fed back for up to 3 attempts.
5. **Report** (`oncall/report.py`): incident write-up with impact, root cause, diff and evidence.

`oncall watch` tails a log and starts an investigation when one error signature repeats.

## Benchmark

`incidents/` holds 8 injected incidents, each a small service with realistic logs (noise and red herrings included), a deploy diff, a visible regression test, and **hidden** edge-case tests the agent never sees.
Bugs: wrong units, empty input, missing field, naive/aware datetimes, off-by-one pagination, connection leak on error, env var type, timeout constant.
One is deliberately misleading: in `06_pool_exhausted` the traceback ends in `db.py` but the bug is in `repo.py`.

Scored on: **localised** (named the true root-cause file), **verified** (regression test red to green), **hidden** (edge-case tests pass, which catches fixes that only silence the visible test).

```
pip install pytest
python bench.py --backend baseline     # no LLM
export ANTHROPIC_API_KEY=...           # then:
python bench.py --backend anthropic    # about 2 minutes
python bench.py --table                # writes RESULTS.md
```

Results are in [`RESULTS.md`](RESULTS.md) (generated from `results/*.json`). The **baseline** (log triage only, no LLM) localises 6/8 incidents and fixes 0/8, which is the gap the LLM closes.
The two it misses are the ones with no traceback (timeout constant) and the misleading one (pool leak).

## Tests

`python -m pytest tests` checks the harness: every incident's visible test fails on the buggy code, and a hand-written reference fix passes both visible and hidden tests. The reference fixes (`tests/oracle_fixes.json`) are only used to validate the harness and are never reported as results.

## Honest limits

- Eight small synthetic incidents are a smoke test, not a claim about real production systems.
- It reads logs, a diff and source. Metrics, traces and multi-service causality are next.
- Fixes are proposals verified against a regression test, so they are only as good as that test.

## Layout

`oncall/` agent · `incidents/` benchmark · `bench.py` scoring · `deck/build_deck.py` pitch deck from results · `DEMO_SCRIPT.md` video outline
