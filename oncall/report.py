from __future__ import annotations

from .agent import Result


def postmortem(res: Result, title: str = "") -> str:
    if not res.reproduced:
        status = "NOT REPRODUCED: the regression test did not fail on the unfixed code, so no fix can be verified"
    elif res.verified:
        status = "VERIFIED: regression test fails before the fix and passes after"
    else:
        status = "UNVERIFIED: no fix passed the regression test"
    c = res.clusters[0] if res.clusters else None
    lines = [f"# Incident report: {title or res.project}", "", f"**Status:** {status}  ", f"**Confidence:** {res.confidence:.0%}  ",
             f"**Attempts:** {res.attempts}  **Time:** {res.seconds}s  **Backend:** {res.backend}", "", "## Impact"]
    if c:
        lines.append(f"- Dominant error: `{c[0]}` x{c[1]}" + (f" (traceback points at `{c[2]}`)" if c[2] else ""))
    lines += ["", "## Root cause", res.root_cause or "_not determined_", "", "## Fix", "```diff", res.diff.strip() or "# no fix proposed", "```", "",
              "## Evidence", f"- Reproduced before fix: {'yes' if res.reproduced else 'no'}", f"- After fix: `{(res.test_after.strip().splitlines() or [''])[-1]}`"]
    if res.errors:
        lines += ["", "## Notes"] + [f"- {e}" for e in res.errors]
    return "\n".join(lines) + "\n"
