"""LLM backends. `anthropic` is the real one; `baseline` and `oracle` exist for evaluation and testing."""
from __future__ import annotations

import json
import os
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


def make_backend(name: str):
    if name == "baseline":
        return BaselineBackend()
    if name == "anthropic":
        return AnthropicBackend()
    raise SystemExit(f"unknown backend {name!r}")
