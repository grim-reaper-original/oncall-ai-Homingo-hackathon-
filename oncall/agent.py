"""The investigation loop: triage -> context -> diagnose -> patch -> verify -> (retry) -> report."""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import logparse, sandbox

SYSTEM = """You are an on-call engineer. A production incident is in progress. You are given error clusters from the
application log, the most recent deploy diff, the service source, and a failing regression test that reproduces the incident.

Find the ROOT CAUSE (not just where the exception surfaced; the failing line is often a symptom) and propose the smallest
correct fix. Rules:
- Only edit files under src/. Never edit tests. Do not swallow exceptions to make an error disappear.
- Preserve behaviour the code does not need to change; other callers and edge cases must keep working.
- Express every change as an exact search/replace edit: `search` must appear EXACTLY ONCE in the file.
Reply with ONLY a JSON object:
{"root_cause": "<1-3 sentences, specific>", "category": "<code-bug|config|dependency|capacity|data>",
 "confidence": <0..1>, "edits": [{"file": "src/...", "search": "...", "replace": "..."}],
 "summary": "<one line suitable for a status update>"}"""


@dataclass
class Result:
    project: str
    backend: str
    reproduced: bool = False
    verified: bool = False
    attempts: int = 0
    root_cause: str = ""
    category: str = ""
    confidence: float = 0.0
    summary: str = ""
    diff: str = ""
    predicted_file: str | None = None
    suspect_file: str | None = None
    clusters: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    test_before: str = ""
    test_after: str = ""
    seconds: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    workdir: Path | None = None


def _read_tree(root: Path, sub: str, limit: int = 250) -> str:
    parts = []
    for p in sorted((root / sub).rglob("*.py")):
        if p.name == "__init__.py" and not p.read_text().strip():
            continue
        lines = p.read_text().splitlines()[:limit]
        parts.append(f"### {p.relative_to(root)}\n" + "\n".join(f"{i+1:4d}  {l}" for i, l in enumerate(lines)))
    return "\n\n".join(parts)


def _tail_log(text: str, n: int = 60) -> str:
    return "\n".join(text.splitlines()[-n:])


def build_prompt(project: Path, cls) -> str:
    diff = (project / "changes.diff")
    log = (project / "logs" / "app.log").read_text()
    sections = ["## Error clusters (ranked)\n" + logparse.summarise(cls)]
    if os.environ.get("ONCALL_NO_DIFF") != "1":  # ablation: bench.py --no-diff withholds the deploy diff entirely
        sections.append("## Recent change (deploy diff)\n" + (diff.read_text() if diff.exists() else "(none provided)"))
    return "\n\n".join(sections + [
        "## Service source\n" + _read_tree(project, "src"),
        "## Failing regression test (reproduces the incident)\n" + _read_tree(project, "tests"),
        "## Log tail\n" + _tail_log(log),
    ])


def parse_reply(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in reply")
    return json.loads(m.group(0))


def investigate(project: Path, backend, max_attempts: int = 3, say=print, keep: bool = True) -> Result:
    t0 = time.time()
    res = Result(project=project.name, backend=backend.name)
    events = logparse.parse((project / "logs" / "app.log").read_text())
    cls = logparse.clusters(events)
    res.clusters = [(c.signature, c.count, c.suspect_file) for c in cls[:4]]
    say(f"[triage] {len(events)} log events, {len(cls)} error/warning clusters")
    if cls:
        top = cls[0]
        res.suspect_file = top.suspect_file
        say(f"[triage] top cluster: {top.level} x{top.count} :: {top.signature}")
        say(f"[triage] traceback suspect: {top.suspect_file or 'none (no traceback)'}")

    base = sandbox.copy_project(project)
    ok, out = sandbox.run_tests(base)
    # Reproduced only on a real assertion failure; a crash or a missing pytest does not count.
    res.reproduced = (not ok) and " failed" in out
    res.test_before = out
    if not res.reproduced:
        say("[repro]  could not reproduce (test passed or the test run errored); stopping")
        res.errors.append("not reproduced: " + out.strip()[-300:])
        res.seconds = round(time.time() - t0, 2)
        return res
    say("[repro]  regression test FAILS as expected (incident reproduced)")

    messages = [{"role": "user", "content": build_prompt(project, cls)}]
    for attempt in range(1, max_attempts + 1):
        res.attempts = attempt
        say(f"[diagnose] attempt {attempt} via {backend.name}")
        system = SYSTEM.replace("the most recent deploy diff, ", "") if os.environ.get("ONCALL_NO_DIFF") == "1" else SYSTEM
        text, usage = backend.complete(system, messages)
        res.tokens_in += usage.get("input_tokens", 0)
        res.tokens_out += usage.get("output_tokens", 0)
        if usage.get("stop_reason") in ("max_tokens", "refusal"):
            res.errors.append(f"attempt {attempt}: stop_reason {usage['stop_reason']}")
        # Replay the assistant turn exactly as returned (thinking blocks included); never send it empty.
        asst = getattr(backend, "last_content", None) or text or "(empty reply)"
        try:
            plan = parse_reply(text)
        except Exception as e:  # malformed reply: tell the model and retry
            messages += [{"role": "assistant", "content": asst}, {"role": "user", "content": f"Your reply was not valid JSON ({e}). Reply with only the JSON object."}]
            res.errors.append(f"attempt {attempt}: bad JSON")
            continue
        res.root_cause = plan.get("root_cause", "")
        res.category = plan.get("category", "")
        res.confidence = float(plan.get("confidence", 0) or 0)
        res.summary = plan.get("summary", "")
        edits = plan.get("edits") or []
        say(f"[diagnose] root cause: {res.root_cause}")
        if not edits:
            res.predicted_file = res.suspect_file
            say("[patch]  no fix proposed")
            break
        res.predicted_file = edits[0].get("file")
        work = sandbox.copy_project(project)
        errs, diff = sandbox.apply_edits(work, edits)
        if errs:
            res.errors += [f"attempt {attempt}: {e}" for e in errs]
            messages += [{"role": "assistant", "content": asst}, {"role": "user", "content": "Your edits could not be applied:\n" + "\n".join(errs) + "\nSend corrected JSON."}]
            say("[patch]  edits rejected: " + "; ".join(errs))
            continue
        ok, out = sandbox.run_tests(work)
        res.diff, res.test_after, res.workdir = diff, out, work
        say(f"[verify] regression test {'PASSES' if ok else 'still FAILS'}")
        if ok and " passed" in out:
            res.verified = res.reproduced  # red before (gated above) and green after
            break
        messages += [{"role": "assistant", "content": asst}, {"role": "user", "content": "The fix was applied but the regression test still fails:\n" + out[-1800:] + "\nRe-diagnose and send corrected JSON (edits apply to the ORIGINAL source)."}]
    res.seconds = round(time.time() - t0, 2)
    return res


def apply_to_project(project: Path, res: Result) -> None:
    """Write the verified fix into the real project (opt-in via --apply)."""
    assert res.verified and res.workdir
    for p in (res.workdir / "src").rglob("*.py"):
        dst = project / p.relative_to(res.workdir)
        if dst.read_text() != p.read_text():
            dst.write_text(p.read_text())
