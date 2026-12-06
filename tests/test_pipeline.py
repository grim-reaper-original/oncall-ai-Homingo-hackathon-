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
def test_incident_is_broken_then_oracle_fix_passes_visible_test_and_regression_guards(project):
    base = sandbox.copy_project(project)
    assert sandbox.run_tests(base)[0] is False, "visible test must fail on the buggy code"
    res = agent.investigate(project, llm.OracleBackend(ORACLE, project.name), say=lambda *_: None)
    assert res.reproduced and res.verified
    (res.workdir / "hidden").mkdir(exist_ok=True)
    for t in (project / "hidden").glob("*.py"):
        (res.workdir / "hidden" / t.name).write_text(t.read_text())
    assert sandbox.run_tests(res.workdir, "hidden")[0], "reference fix must also pass the regression guards (hidden/)"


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


def _mini_project(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x = 1\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "t.py").write_text("assert True\n")
    (tmp_path / "meta.json").write_text("{}\n")
    return tmp_path


def test_path_traversal_out_of_src_is_rejected(tmp_path):
    root = _mini_project(tmp_path)
    for f in ["src/../tests/t.py", "src/../meta.json", "/src/a.py", str(root / "src" / "a.py"), "src/../../outside.py"]:
        errs, _ = sandbox.apply_edits(root, [{"file": f, "search": "True", "replace": "False"}])
        assert errs, f
    assert (root / "tests" / "t.py").read_text() == "assert True\n"


def test_edits_to_tests_are_rejected_even_through_a_symlink(tmp_path):
    root = _mini_project(tmp_path)
    errs, _ = sandbox.apply_edits(root, [{"file": "tests/t.py", "search": "True", "replace": "False"}])
    assert errs
    (root / "src" / "link.py").symlink_to(root / "tests" / "t.py")
    errs, _ = sandbox.apply_edits(root, [{"file": "src/link.py", "search": "True", "replace": "False"}])
    assert errs and (root / "tests" / "t.py").read_text() == "assert True\n"


def test_not_reproduced_is_never_verified(tmp_path):
    import shutil
    from oncall import report
    project = tmp_path / INCIDENTS[0].name
    shutil.copytree(INCIDENTS[0], project)
    fixes = json.loads(ORACLE.read_text())[project.name]
    assert sandbox.apply_edits(project, fixes)[0] == []  # bug already fixed: the test cannot fail
    res = agent.investigate(project, llm.OracleBackend(ORACLE, project.name), say=lambda *_: None)
    assert res.reproduced is False and res.verified is False
    assert "NOT REPRODUCED" in report.postmortem(res)


def test_retry_history_never_sends_an_empty_assistant_turn():
    project = INCIDENTS[0]
    good = llm.OracleBackend(ORACLE, project.name)
    seen = []

    class Flaky(llm.Backend):
        name = "flaky"
        calls = 0

        def complete(self, system, messages):
            seen.append([dict(m) for m in messages])
            self.calls += 1
            if self.calls == 1:
                return "", {"stop_reason": "max_tokens"}
            return good.complete(system, messages)

    res = agent.investigate(project, Flaky(), say=lambda *_: None)
    assert res.verified and res.attempts == 2
    assert all(m["content"] for m in seen[1] if m["role"] == "assistant")
    assert any("stop_reason max_tokens" in e for e in res.errors)


def test_no_diff_ablation_withholds_the_deploy_diff(monkeypatch):
    project = INCIDENTS[0]
    cls = logparse.clusters(logparse.parse((project / "logs" / "app.log").read_text()))
    assert "deploy diff" in agent.build_prompt(project, cls)
    monkeypatch.setenv("ONCALL_NO_DIFF", "1")
    prompt = agent.build_prompt(project, cls)
    assert "deploy diff" not in prompt and (project / "changes.diff").read_text().splitlines()[0] not in prompt


def test_regression_guards_mostly_pass_on_unfixed_code():
    """Documents a benchmark limit stated in the README: the guards detect fixes that break other behaviour,
    not fixes that miss the bug (they already pass on the unfixed code in 5 of 8 incidents)."""
    import shutil
    passing = []
    for project in INCIDENTS:
        work = sandbox.copy_project(project)
        shutil.copytree(project / "hidden", work / "hidden")
        if sandbox.run_tests(work, "hidden")[0]:
            passing.append(project.name[:2])
    assert passing == ["03", "04", "06", "07", "08"]


def test_claudecode_backend_parses_reply_and_renders_history(monkeypatch, tmp_path):
    import subprocess
    calls = []
    reply = {"type": "result", "is_error": False, "result": '{"edits": []}', "stop_reason": "end_turn",
             "usage": {"input_tokens": 3, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 7, "output_tokens": 9},
             "modelUsage": {"claude-aux-0": {"outputTokens": 21}, "claude-test-1": {"outputTokens": 9}}}

    def fake_run(cmd, input, cwd, **kw):
        calls.append((cmd, input, cwd))
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(reply), stderr="")

    monkeypatch.setenv("ONCALL_CLAUDE_BIN", "/bin/claude-stub")
    be = llm.ClaudeCodeBackend(run=fake_run)
    history = [{"role": "user", "content": "INCIDENT CONTEXT"},
               {"role": "assistant", "content": '{"edits": [{"file": "src/x.py"}]}'},
               {"role": "user", "content": "The fix was applied but the regression test still fails: AssertionError"}]
    text, usage = be.complete("SYS", history)
    assert agent.parse_reply(text) == {"edits": []}
    assert usage == {"input_tokens": 110, "output_tokens": 9, "stop_reason": "end_turn"}
    assert be.name == "claudecode (claude-test-1)"
    assert be.aux_models == ["claude-aux-0"]
    cmd, prompt, cwd = calls[0]
    assert cmd[:4] == ["/bin/claude-stub", "-p", "--output-format", "json"]
    assert cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--system-prompt") + 1] == "SYS"
    assert "--no-session-persistence" in cmd and "--strict-mcp-config" in cmd
    order = [prompt.index(s) for s in ("INCIDENT CONTEXT", "=== ASSISTANT ===", '"src/x.py"', "still fails: AssertionError")]
    assert order == sorted(order) and prompt.rstrip().endswith("ONLY the JSON object.")
    assert cwd != str(ROOT) and not Path(cwd).exists()  # ran in an empty temp dir, removed afterwards


def test_claudecode_backend_stops_on_usage_limit_and_retries_transient(monkeypatch):
    import subprocess
    monkeypatch.setenv("ONCALL_CLAUDE_BIN", "/bin/claude-stub")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    out = iter([{"is_error": True, "result": "API Error: 529 overloaded"},
                {"is_error": False, "result": "{}", "usage": {}, "modelUsage": {}}])
    be = llm.ClaudeCodeBackend(run=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, json.dumps(next(out)), ""))
    assert be.complete("S", [{"role": "user", "content": "x"}])[0] == "{}"
    be = llm.ClaudeCodeBackend(run=lambda cmd, **kw: subprocess.CompletedProcess(
        cmd, 1, json.dumps({"is_error": True, "result": "Claude usage limit reached. Your limit will reset at 5pm"}), ""))
    with pytest.raises(SystemExit, match="usage limit reached"):
        be.complete("S", [{"role": "user", "content": "x"}])
