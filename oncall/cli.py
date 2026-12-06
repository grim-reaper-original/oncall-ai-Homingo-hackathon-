from __future__ import annotations

import argparse
from pathlib import Path

from . import agent, llm, report, watch as watchmod


def main(argv=None):
    ap = argparse.ArgumentParser(prog="oncall", description="AI on-call engineer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    inv = sub.add_parser("investigate", help="triage logs, diagnose, patch and verify one service")
    inv.add_argument("project", type=Path)
    inv.add_argument("--backend", default="anthropic", choices=["anthropic", "claudecode", "baseline"])
    inv.add_argument("--apply", action="store_true", help="write the verified fix into the project")
    inv.add_argument("--out", type=Path, default=None, help="write the incident report here")
    w = sub.add_parser("watch", help="tail a log and investigate when an error repeats")
    w.add_argument("project", type=Path)
    w.add_argument("--backend", default="anthropic", choices=["anthropic", "claudecode", "baseline"])
    w.add_argument("--threshold", type=int, default=3)
    w.add_argument("--once", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "investigate":
        res = agent.investigate(a.project, llm.make_backend(a.backend))
        text = report.postmortem(res, a.project.name)
        print("\n" + text)
        if a.out:
            a.out.write_text(text)
        if a.apply and res.verified:
            agent.apply_to_project(a.project, res)
            print(f"[apply] fix written to {a.project}/src")
        return 0 if res.verified else 1

    def handle(sig):
        res = agent.investigate(a.project, llm.make_backend(a.backend))
        print(report.postmortem(res, a.project.name))

    watchmod.watch(a.project / "logs" / "app.log", handle, a.threshold, once=a.once)


if __name__ == "__main__":
    raise SystemExit(main())
