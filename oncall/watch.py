"""Watch a log file; when one error signature repeats, hand the project to the agent."""
from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

from . import logparse


def detect(lines: list[str], threshold: int = 3) -> str | None:
    """Return the first error signature seen at least `threshold` times in `lines`."""
    evs = logparse.parse("\n".join(lines))
    counts = Counter(logparse.signature(e) for e in evs if logparse.LEVEL_RANK[e.level] >= 3)
    for sig, n in counts.most_common():
        if n >= threshold:
            return sig
    return None


def watch(log: Path, on_incident, threshold: int = 3, interval: float = 2.0, window: int = 400, once: bool = False):
    # --once replays the whole file (demo/CI); otherwise only new lines are watched.
    pos = 0 if once else log.stat().st_size
    buf: list[str] = []
    fired: set[str] = set()
    while True:
        with log.open() as fh:
            fh.seek(pos)
            new = fh.read()
            pos = fh.tell()
        if new:
            buf = (buf + new.splitlines())[-window:]
            sig = detect(buf, threshold)
            if sig and sig not in fired:
                fired.add(sig)
                print(f"[watch] incident detected: {sig}")
                on_incident(sig)
                if once:
                    return
        elif once:
            return
        time.sleep(interval)
