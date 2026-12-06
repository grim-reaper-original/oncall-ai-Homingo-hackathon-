"""LLM backends. `anthropic` (Messages API key) and `claudecode` (Claude Code print mode on a subscription login)
are the real ones; `baseline` and `oracle` exist for evaluation and testing."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "claude-sonnet-5-5"


class Backend:
    name = "base"

    def complete(self, system: str, messages: list[dict]) -> tuple[str, dict]:
        raise NotImplementedError


class AnthropicBackend(Backend):
    name = "anthropic"

    def __init__(self, model: str | None = None):
        self.key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.key:
            raise SystemExit("ANTHROPIC_API_KEY is not set (use --backend baseline to run without an LLM).")
        self.model = model or os.environ.get("ONCALL_MODEL", DEFAULT_MODEL)
        self.name = f"anthropic:{self.model}"

    def complete(self, system, messages):
        # Thinking is on by default and counts against max_tokens, so leave room for it.
        body = json.dumps({"model": self.model, "max_tokens": 16000, "system": system, "messages": messages}).encode()
        for attempt in range(4):
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages", data=body, method="POST",
                headers={"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    data = json.load(r)
                self.last_content = data["content"]  # replayed unchanged on retries (thinking blocks included)
                usage = dict(data.get("usage", {}), stop_reason=data.get("stop_reason"))
                text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
                return text, usage
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 529) and attempt < 3:
                    time.sleep(2 ** attempt * 2)
                    continue
                if e.code in (429, 500, 502, 503, 529):
                    raise RuntimeError(f"Anthropic API error {e.code} after retries: {e.read().decode()[:300]}")
                raise SystemExit(f"Anthropic API error {e.code}: {e.read().decode()[:300]}")  # bad key/model: stop
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < 3:
                    time.sleep(2 ** attempt * 2)
                    continue
                raise RuntimeError(f"Anthropic API unreachable: {e}")
        raise RuntimeError("Anthropic API: retries exhausted")


class BaselineBackend(Backend):
    """No LLM: log triage + traceback localisation only. Never proposes a fix."""
    name = "baseline"

    def complete(self, system, messages):
        return json.dumps({"root_cause": "(baseline: localisation only, no diagnosis)", "category": "unknown",
                           "confidence": 0.0, "edits": [], "summary": ""}), {}


class OracleBackend(Backend):
    """Returns hand-written reference fixes. Used ONLY to validate the harness, never reported as a result."""
    name = "oracle"

    def __init__(self, fixes_path: str | Path, incident: str):
        self.edits = json.loads(Path(fixes_path).read_text())[incident]

    def complete(self, system, messages):
        return json.dumps({"root_cause": "oracle", "category": "oracle", "confidence": 1.0,
                           "edits": self.edits, "summary": "reference fix"}), {}


def render_history(messages: list[dict]) -> str:
    """Claude Code print mode takes one prompt, so a multi-turn retry history is rendered into a single text."""
    def text(content):
        if isinstance(content, str):
            return content
        return "".join(b.get("text", "") for b in content if b.get("type") == "text")
    if len(messages) == 1:
        return text(messages[0]["content"])
    parts = ["The conversation so far, oldest first. Your earlier replies are under ASSISTANT.", ""]
    for m in messages:
        parts += [f"=== {m['role'].upper()} ===", text(m["content"]), ""]
    parts.append("Reply to the last USER message with ONLY the JSON object.")
    return "\n".join(parts)


class ClaudeCodeBackend(Backend):
    """Runs `claude -p` (Claude Code print mode) on the user's own Claude login: no tools, no MCP servers, no
    settings files, no slash commands, no saved session, from an empty temp directory, so the nested call can only
    return text. Set ONCALL_CLAUDE_BIN if `claude` is not on PATH, ONCALL_MODEL to pick a model."""
    TRANSIENT = ("overloaded", "529", "500", "502", "503", "timed out", "ECONNRESET", "network")
    LIMIT = ("usage limit", "rate limit", "limit reached", "limit will reset", "out of extra usage")

    def __init__(self, model: str | None = None, timeout: int = 900, run=subprocess.run):
        self.bin = os.environ.get("ONCALL_CLAUDE_BIN") or shutil.which("claude")
        if not self.bin:
            raise SystemExit("`claude` not found: install Claude Code or set ONCALL_CLAUDE_BIN to its binary.")
        self.model = model or os.environ.get("ONCALL_MODEL")
        self.timeout, self.run = timeout, run
        self.models: list[str] = []
        self.aux_models: list[str] = []  # Claude Code's own auxiliary calls; not the model that answered
        self.name = "claudecode"

    def _call(self, system: str, prompt: str) -> dict:
        cmd = [self.bin, "-p", "--output-format", "json", "--tools", "", "--system-prompt", system,
               "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands"]
        if self.model:
            cmd += ["--model", self.model]
        with tempfile.TemporaryDirectory(prefix="oncall-cc-") as empty:
            p = self.run(cmd, input=prompt, cwd=empty, capture_output=True, text=True, timeout=self.timeout)
        try:
            data = json.loads(p.stdout)
        except (json.JSONDecodeError, TypeError):
            data = {"is_error": True, "result": (p.stdout or "") + (p.stderr or "")}
        if p.returncode != 0 and not data.get("is_error"):
            data = {"is_error": True, "result": (p.stderr or p.stdout or f"exit code {p.returncode}")}
        return data

    def complete(self, system, messages):
        prompt = render_history(messages)
        for attempt in range(2):
            try:
                data = self._call(system, prompt)
            except subprocess.TimeoutExpired:
                data = {"is_error": True, "result": f"claude -p timed out after {self.timeout}s"}
            if not data.get("is_error"):
                break
            msg = str(data.get("result") or data.get("subtype") or "unknown error")
            if any(k in msg.lower() for k in self.LIMIT):
                raise SystemExit(f"Claude Code usage limit, stopping: {msg}")
            if attempt == 0 and any(k.lower() in msg.lower() for k in self.TRANSIENT):
                time.sleep(15)
                continue
            raise RuntimeError(f"claude -p failed: {msg[:500]}")
        u = data.get("usage") or {}
        # modelUsage also lists models Claude Code uses for its own small auxiliary calls. The reply comes from the
        # model whose output tokens match the top-level usage; the label names that model only.
        mu = data.get("modelUsage") or {}
        main = [m for m, v in mu.items() if v.get("outputTokens") == u.get("output_tokens")] or \
               sorted(mu, key=lambda m: -(mu[m].get("outputTokens") or 0))[:1]
        for m in main:
            if m not in self.models:
                self.models.append(m)
        for m in mu:
            if m not in main and m not in self.aux_models:
                self.aux_models.append(m)
        if self.models:
            self.name = f"claudecode ({', '.join(self.models)})"
        usage = {"input_tokens": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                 + u.get("cache_read_input_tokens", 0),
                 "output_tokens": u.get("output_tokens", 0), "stop_reason": data.get("stop_reason")}
        return str(data.get("result") or ""), usage


def make_backend(name: str):
    if name == "baseline":
        return BaselineBackend()
    if name == "anthropic":
        return AnthropicBackend()
    if name == "claudecode":
        return ClaudeCodeBackend()
    raise SystemExit(f"unknown backend {name!r}")
