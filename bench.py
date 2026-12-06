"""Benchmark: run the agent on every incident and score it on things the agent never sees.

  python bench.py --backend anthropic      # needs ANTHROPIC_API_KEY
  python bench.py --backend baseline       # no LLM
  python bench.py --table                  # merge results/*.json into RESULTS.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from oncall import agent, llm, sandbox

ROOT = Path(__file__).parent
INC = ROOT / "incidents"
OUT = ROOT / "results"


def score(project: Path, backend) -> dict:
    meta = json.loads((project / "meta.json").read_text())
    res = agent.investigate(project, backend, say=lambda *_: None)
    hidden = False
    if res.verified and res.workdir:
        (res.workdir / "hidden").mkdir(exist_ok=True)
        for t in (project / "hidden").glob("*.py"):
            (res.workdir / "hidden" / t.name).write_text(t.read_text())
        hidden, _ = sandbox.run_tests(res.workdir, "hidden")
    return {
        "incident": project.name, "title": meta["title"],
        "localised": res.predicted_file == meta["root_cause_file"],
        "predicted_file": res.predicted_file, "truth_file": meta["root_cause_file"],
        "reproduced": res.reproduced, "verified": res.verified, "hidden_pass": hidden,
        "attempts": res.attempts, "seconds": res.seconds,
        "tokens_in": res.tokens_in, "tokens_out": res.tokens_out, "root_cause": res.root_cause,
    }


def error_row(project: Path, e: Exception) -> dict:
    return {"incident": project.name, "title": "", "localised": False, "predicted_file": None, "truth_file": "",
            "reproduced": False, "verified": False, "hidden_pass": False, "attempts": 0, "seconds": 0,
            "tokens_in": 0, "tokens_out": 0, "root_cause": "", "error": str(e)[:300]}


def table() -> str:
    rows = ["# Benchmark results", "", "8 injected production incidents. *Localised* = named the true root-cause file. *Verified* = regression test goes red to green. "
            "*Hidden* = extra edge-case tests the agent never saw (guards against overfitting the visible test).", "",
            "| Backend | Localised | Verified fix | Hidden tests pass | Avg time (s) | Avg tokens |", "|---|---|---|---|---|---|"]
    for f in sorted(OUT.glob("*.json")):
        d = json.loads(f.read_text())
        r, n = d["rows"], len(d["rows"])
        rows.append(f"| {d['backend']} | {sum(x['localised'] for x in r)}/{n} | {sum(x['verified'] for x in r)}/{n} | {sum(x['hidden_pass'] for x in r)}/{n} | "
                    f"{sum(x['seconds'] for x in r)/n:.1f} | {sum(x['tokens_in']+x['tokens_out'] for x in r)//n} |")
    rows += ["", "## Per incident", ""]
    for f in sorted(OUT.glob("*.json")):
        d = json.loads(f.read_text())
        rows += [f"### {d['backend']}", "", "| Incident | Localised | Verified | Hidden | Attempts |", "|---|---|---|---|---|"]
        rows += [f"| {x['incident']} | {'yes' if x['localised'] else 'no'} | {'yes' if x['verified'] else 'no'} | {'yes' if x['hidden_pass'] else 'no'} | {x['attempts']} |" for x in d["rows"]]
        rows.append("")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["anthropic", "baseline"])
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    if a.table:
        (ROOT / "RESULTS.md").write_text(table() + "\n")
        print(table())
        return
    be = llm.make_backend(a.backend)
    rows = []
    OUT.mkdir(exist_ok=True)
    for p in sorted(INC.iterdir()):
        try:
            r = score(p, be)
        except Exception as e:  # one failed API call must not lose the other incidents
            r = error_row(p, e)
            print(f"{p.name:<30} ERROR: {e}", flush=True)
        rows.append(r)
        print(f"{r['incident']:<30} localised={r['localised']!s:<5} verified={r['verified']!s:<5} hidden={r['hidden_pass']!s:<5} attempts={r['attempts']} {r['seconds']}s", flush=True)
        # written after every incident, so a crash keeps what was measured
        (OUT / f"{a.backend}.json").write_text(json.dumps({"backend": be.name, "rows": rows}, indent=2) + "\n")
    n = len(rows)
    print(f"\n{be.name}: localised {sum(r['localised'] for r in rows)}/{n}, verified {sum(r['verified'] for r in rows)}/{n}, hidden {sum(r['hidden_pass'] for r in rows)}/{n}")


if __name__ == "__main__":
    sys.exit(main())
