"""Benchmark: run the agent on every incident and score it on things the agent never sees.

  python bench.py --backend baseline                   # no LLM: log triage only
  python bench.py --backend heuristic                  # no LLM: "last-deploy file" and "rollback" rows
  python bench.py --backend anthropic                  # needs ANTHROPIC_API_KEY
  python bench.py --backend anthropic --no-diff        # ablation: the deploy diff is withheld
  python bench.py --backend anthropic --runs 3         # repeat every incident 3 times
  python bench.py --table                              # merge results/*.json into RESULTS.md

Regression guards are the tests in each incident's hidden/ directory. The agent never sees them. They check
behaviour the visible test does not cover (other callers, edge cases); they are run only on a verified fix.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from oncall import agent, llm, sandbox

ROOT = Path(__file__).parent
INC = ROOT / "incidents"
OUT = ROOT / "results"
ORDER = ["baseline", "heuristic-last-deploy", "heuristic-rollback", "anthropic", "anthropic-nodiff", "claudecode", "claudecode-nodiff"]


def incidents() -> list[Path]:
    return sorted(p for p in INC.iterdir() if p.is_dir())


def run_guards(project: Path, workdir: Path) -> bool:
    """Run the regression guards (the hidden/ tests) against a fixed copy."""
    shutil.copytree(project / "hidden", workdir / "hidden", dirs_exist_ok=True)
    return sandbox.run_tests(workdir, "hidden")[0]


def row(project: Path, **kw) -> dict:
    meta = json.loads((project / "meta.json").read_text())
    r = {"incident": project.name, "title": meta["title"], "localised": False, "predicted_file": None,
         "truth_file": meta["root_cause_file"], "reproduced": False, "verified": False, "guards_pass": False,
         "attempts": 0, "seconds": 0.0, "tokens_in": 0, "tokens_out": 0, "root_cause": ""}
    r.update(kw)
    return r


def score(project: Path, backend) -> dict:
    meta = json.loads((project / "meta.json").read_text())
    res = agent.investigate(project, backend, say=lambda *_: None)
    guards = run_guards(project, res.workdir) if res.verified and res.workdir else False
    return row(project, localised=res.predicted_file == meta["root_cause_file"], predicted_file=res.predicted_file,
               reproduced=res.reproduced, verified=res.verified, guards_pass=guards, attempts=res.attempts,
               seconds=res.seconds, tokens_in=res.tokens_in, tokens_out=res.tokens_out, root_cause=res.root_cause,
               errors=res.errors)


def error_row(project: Path, e: Exception) -> dict:
    return row(project, error=str(e)[:300])


# ---- heuristic rows: no LLM ------------------------------------------------------------------------------

def diff_files(diff: str) -> list[str]:
    return re.findall(r"^\+\+\+ b/(\S+)", diff, re.M)


def last_deploy(project: Path) -> dict:
    """Blame the first file the last deploy touched. Proposes no fix."""
    t0 = time.time()
    meta = json.loads((project / "meta.json").read_text())
    files = diff_files((project / "changes.diff").read_text())
    pred = files[0] if files else None
    ok, out = sandbox.run_tests(sandbox.copy_project(project))
    return row(project, localised=pred == meta["root_cause_file"], predicted_file=pred,
               reproduced=(not ok) and " failed" in out, seconds=round(time.time() - t0, 2))


def rollback(project: Path) -> dict:
    """Reverse-apply the last deploy diff in a sandbox copy. A diff that does not reverse-apply cleanly is not a fix."""
    if not shutil.which("patch"):
        raise SystemExit("the rollback heuristic needs the `patch` program")
    t0 = time.time()
    work = sandbox.copy_project(project)
    ok, out = sandbox.run_tests(work)
    reproduced = (not ok) and " failed" in out
    p = subprocess.run(["patch", "-R", "-p1", "-f", "-s", "--no-backup-if-mismatch", "--reject-file=-"],
                       cwd=work, input=(project / "changes.diff").read_text(), text=True, capture_output=True)
    applied = p.returncode == 0
    verified = guards = False
    if applied and reproduced:
        ok, out = sandbox.run_tests(work)
        verified = ok and " passed" in out
        guards = run_guards(project, work) if verified else False
    return row(project, localised=None, reproduced=reproduced, verified=verified, guards_pass=guards,
               seconds=round(time.time() - t0, 2), root_cause="" if applied else "diff does not reverse-apply cleanly")


# ---- reporting -------------------------------------------------------------------------------------------

def load_results() -> list[tuple[str, dict]]:
    files = {f.stem: json.loads(f.read_text()) for f in OUT.glob("*.json")}
    keys = [k for k in ORDER if k in files] + sorted(k for k in files if k not in ORDER)
    return [(k, files[k]) for k in keys]


def frac(rows: list[dict], key: str) -> str:
    """'x/n' over all rows (n = incidents x runs), or 'n/a' when the row does not measure this."""
    vals = [r.get(key) for r in rows]
    if all(v is None for v in vals):
        return "n/a"
    return f"{sum(bool(v) for v in vals)}/{len(rows)}"


def summary_rows() -> list[list[str]]:
    return [[d["backend"], frac(d["rows"], "localised"), frac(d["rows"], "verified"), frac(d["rows"], "guards_pass")]
            for _, d in load_results()]


def table() -> str:
    lines = ["# Benchmark results", "",
             "8 synthetic incidents. *Localised* = named the true root-cause file. *Verified* = the regression test failed "
             "before the fix and passes after it. *Regression guards* = extra tests the agent never sees, run on verified "
             "fixes only; they check behaviour the visible test does not cover (other callers, edge cases). With `--runs N` the "
             "counts are out of 8 x N. *n/a* = the row does not measure this.",
             "", "| Backend | Localised | Verified fix | Regression guards pass | Avg time per incident (s) | Avg tokens |",
             "|---|---|---|---|---|---|"]
    for _, d in load_results():
        r, n = d["rows"], len(d["rows"])
        lines.append(f"| {d['backend']} | {frac(r, 'localised')} | {frac(r, 'verified')} | {frac(r, 'guards_pass')} | "
                     f"{sum(x['seconds'] for x in r) / n:.1f} | {sum(x['tokens_in'] + x['tokens_out'] for x in r) // n} |")
    walls = [f"{d['backend']}: {d['wall_seconds']:.0f} s" for _, d in load_results() if d.get("wall_seconds")]
    if walls:
        lines += ["", "Wall-clock time of one full benchmark run: " + "; ".join(walls) + "."]
    lines += ["", "## Per incident", ""]
    yn = lambda v: "n/a" if v is None else ("yes" if v else "no")
    for _, d in load_results():
        lines += [f"### {d['backend']}", "", "| Incident | Run | Localised | Verified | Regression guards | Attempts | Note |",
                  "|---|---|---|---|---|---|---|"]
        for x in d["rows"]:
            note = x.get("error") or (x["root_cause"] if x["root_cause"].startswith("diff does not") else "")
            lines.append(f"| {x['incident']} | {x.get('run', 1)} | {yn(x['localised'])} | {yn(x['verified'])} | "
                         f"{yn(x['guards_pass'])} | {x['attempts']} | {note} |")
        lines.append("")
    return "\n".join(lines)


def write(name: str, label: str, rows: list[dict], runs: int, wall: float | None = None, aux: list | None = None) -> None:
    OUT.mkdir(exist_ok=True)
    d = {"backend": label, "runs": runs, "rows": rows}
    if aux:
        d["auxiliary_models"] = aux  # claudecode: models Claude Code used for its own small calls, not for the answers
    if wall is not None:
        d["wall_seconds"] = round(wall, 1)
    (OUT / f"{name}.json").write_text(json.dumps(d, indent=2) + "\n")


def show(r: dict) -> None:
    print(f"{r['incident']:<30} run={r.get('run', 1)} localised={r['localised']!s:<5} verified={r['verified']!s:<5} "
          f"guards={r['guards_pass']!s:<5} attempts={r['attempts']} {r['seconds']}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["anthropic", "claudecode", "baseline", "heuristic"])
    ap.add_argument("--no-diff", action="store_true", help="withhold the deploy diff from the LLM (ablation)")
    ap.add_argument("--runs", type=int, default=1, help="repeat every incident N times (counts are out of 8 x N)")
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    if a.table:
        (ROOT / "RESULTS.md").write_text(table() + "\n")
        print(table())
        return
    if not a.backend:
        ap.error("--backend or --table is required")
    if a.runs < 1:
        ap.error("--runs must be at least 1")

    if a.backend == "heuristic":
        for name, label, fn in [("heuristic-last-deploy", "heuristic: last-deploy file", last_deploy),
                                ("heuristic-rollback", "heuristic: rollback", rollback)]:
            t0, rows = time.time(), []
            for p in incidents():
                rows.append(fn(p))
                show(rows[-1])
            write(name, label, rows, 1, wall=time.time() - t0)
        return

    if a.no_diff:
        os.environ["ONCALL_NO_DIFF"] = "1"
    be = llm.make_backend(a.backend)
    name = a.backend + ("-nodiff" if a.no_diff else "")
    suffix = " (no deploy diff)" if a.no_diff else ""
    label = be.name + suffix
    t0, rows = time.time(), []
    for run in range(1, a.runs + 1):
        for p in incidents():
            try:
                r = score(p, be)
            except Exception as e:  # one failed API call must not lose the other incidents
                r = error_row(p, e)
                print(f"{p.name:<30} ERROR: {e}", flush=True)
            r["run"] = run
            rows.append(r)
            label = be.name + suffix  # the claudecode label names the model only after its first reply
            show(r)
            write(name, label, rows, a.runs, aux=getattr(be, "aux_models", None))  # after every incident
    wall = time.time() - t0
    write(name, label, rows, a.runs, wall=wall, aux=getattr(be, "aux_models", None))
    print(f"\n{label}: localised {frac(rows, 'localised')}, verified {frac(rows, 'verified')}, "
          f"regression guards {frac(rows, 'guards_pass')}; wall clock {wall:.0f} s")


if __name__ == "__main__":
    sys.exit(main())
