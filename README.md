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
- **regression guards**: run on verified fixes only; they check that the fix does not break other behaviour of the service.

Rows:
- **baseline**: log triage only, no LLM; it names the deepest traceback frame in `src/`.
- **heuristic: last-deploy file**: blames the first file in the deploy diff, no LLM.
- **heuristic: rollback**: reverse-applies the deploy diff with `patch -R` in a sandbox; a diff that does not reverse-apply cleanly counts as not fixed.
- **anthropic**: the LLM agent with all context.
- **anthropic (no deploy diff)**: the same agent with the deploy diff withheld (ablation).

```
pip install pytest
python bench.py --backend baseline             # no LLM
python bench.py --backend heuristic            # no LLM: last-deploy file and rollback
export ANTHROPIC_API_KEY=...                   # then:
python bench.py --backend anthropic
python bench.py --backend anthropic --no-diff  # ablation: no deploy diff
python bench.py --table                        # writes RESULTS.md from every results/*.json
```
`--runs N` repeats every incident N times; counts are then out of 8 x N.

All numbers are in [`RESULTS.md`](RESULTS.md), generated from `results/*.json`.

## Benchmark limits

- The incidents are synthetic and small: each service has one or two modules besides `server.py`. They are a smoke test, not a claim about real production systems.
- The visible regression tests describe the expected behaviour (for example `test_coupon_is_optional`), which a real 3 AM incident would not come with.
- The deploy diff names the root-cause file in 7 of 8 incidents (the *last-deploy file* row measures this), and reversing it fixes 2 of 8 (the *rollback* row). That is why the no-diff ablation and the heuristic rows exist: the LLM result should be read against them.
- The regression guards already pass on the unfixed code in 5 of 8 incidents; they detect fixes that break other behaviour, not fixes that miss the bug.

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
