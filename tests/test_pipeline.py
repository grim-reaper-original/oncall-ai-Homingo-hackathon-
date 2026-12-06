"""Harness self-tests. The oracle backend replays hand-written fixes to prove the pipeline works;
it says nothing about LLM quality (see bench.py for that)."""
import json
from pathlib import Path

import pytest

from oncall import agent, llm, logparse, sandbox, watch

ROOT = Path(__file__).parent.parent
INCIDENTS = sorted(p for p in (ROOT / "incidents").iterdir() if p.is_dir())
ORACLE = ROOT / "tests" / "oracle_fixes.json"


@pytest.mark.parametrize("project", INCIDENTS, ids=lambda p: p.name)
def test_incident_is_broken_then_oracle_fix_passes_visible_and_hidden(project):
    base = sandbox.copy_project(project)
    assert sandbox.run_tests(base)[0] is False, "visible test must fail on the buggy code"
    res = agent.investigate(project, llm.OracleBackend(ORACLE, project.name), say=lambda *_: None)
    assert res.reproduced and res.verified
    (res.workdir / "hidden").mkdir(exist_ok=True)
    for t in (project / "hidden").glob("*.py"):
        (res.workdir / "hidden" / t.name).write_text(t.read_text())
    assert sandbox.run_tests(res.workdir, "hidden")[0], "reference fix must also satisfy hidden tests"


def test_edits_outside_src_and_ambiguous_edits_are_rejected(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x = 1\nx = 1\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "t.py").write_text("assert True\n")
    errs, _ = sandbox.apply_edits(tmp_path, [{"file": "tests/t.py", "search": "True", "replace": "False"},
                                             {"file": "src/a.py", "search": "x = 1", "replace": "x = 2"}])
    assert len(errs) == 2


def test_log_triage_prefers_errors_over_warning_noise():
    log = (INCIDENTS[0] / "logs" / "app.log").read_text()
    top = logparse.clusters(logparse.parse(log))[0]
    assert top.level == "ERROR" and top.suspect_file == "src/svc/pricing.py"


def test_pool_incident_traceback_misleads_baseline():
    log = (ROOT / "incidents" / "06_pool_exhausted" / "logs" / "app.log").read_text()
    cls = logparse.clusters(logparse.parse(log))
    assert cls[0].suspect_file == "src/svc/db.py"  # symptom location; the true cause is src/svc/repo.py


def test_watch_detects_repeated_error():
    log = (INCIDENTS[2] / "logs" / "app.log").read_text().splitlines()
    assert watch.detect(log, threshold=3) is not None
    assert watch.detect(log[:5], threshold=3) is None


def test_parse_reply_tolerates_prose_around_json():
    assert agent.parse_reply('Sure!\n{"edits": []}\nDone')["edits"] == []
