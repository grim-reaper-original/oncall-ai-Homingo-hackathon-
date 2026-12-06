"""Run candidate fixes in a throwaway copy of the project, never in place."""
from __future__ import annotations

import difflib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# hidden/ holds the regression guards and meta.json the ground truth: neither is ever copied into the agent's sandbox.
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "hidden", "meta.json")


def copy_project(project: Path) -> Path:
    dst = Path(tempfile.mkdtemp(prefix="oncall-")) / project.name
    shutil.copytree(project, dst, ignore=IGNORE)
    return dst


def apply_edits(root: Path, edits: list[dict]) -> tuple[list[str], str]:
    """Apply exact search/replace edits. Returns (errors, unified diff). Only src/ may change."""
    errors: list[str] = []
    diffs: list[str] = []
    root_real = root.resolve()
    src_real = (root / "src").resolve()
    for e in edits:
        rel = str(e.get("file", ""))
        target = root / rel
        path = target.resolve()
        # The resolved path must lie inside <root>/src, src itself must not point outside the project,
        # and no ".." or symlink is allowed on the way. Tests, logs and meta.json can never be edited.
        if (Path(rel).is_absolute() or ".." in Path(rel).parts or target.is_symlink()
                or root_real not in src_real.parents or src_real not in path.parents):
            errors.append(f"edit rejected: {rel!r} is outside src/")
            continue
        if not path.is_file():
            errors.append(f"edit rejected: {rel} does not exist")
            continue
        text = path.read_text()
        search, replace = e.get("search", ""), e.get("replace", "")
        if not search or text.count(search) != 1:
            errors.append(f"edit rejected: search text must match exactly once in {rel} (matched {text.count(search) if search else 0})")
            continue
        new = text.replace(search, replace)
        path.write_text(new)
        diffs.append("".join(difflib.unified_diff(text.splitlines(True), new.splitlines(True), f"a/{rel}", f"b/{rel}")))
    return errors, "".join(diffs)


def run_tests(root: Path, tests_dir: str = "tests", timeout: int = 60) -> tuple[bool, str]:
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")
    try:
        p = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider", tests_dir],
            cwd=root, env=env, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"tests timed out after {timeout}s"
    return p.returncode == 0, (p.stdout + p.stderr)[-3000:]
