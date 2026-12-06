"""Turn a raw application log into ranked error clusters."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LINE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?)\s+"
    r"(DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL)\s+(\S+)\s+(.*)$"
)
FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+), in (\S+)')
LEVEL_RANK = {"DEBUG": 0, "INFO": 1, "WARN": 2, "WARNING": 2, "ERROR": 3, "CRITICAL": 4}


@dataclass
class Event:
    ts: str
    level: str
    logger: str
    msg: str
    trace: list[str] = field(default_factory=list)

    @property
    def frames(self) -> list[tuple[str, int, str]]:
        return [(m[1], int(m[2]), m[3]) for l in self.trace if (m := FRAME.match(l))]

    @property
    def exception_line(self) -> str:
        for l in reversed(self.trace):
            if l.strip() and not l.startswith((" ", "\t")):
                return l.strip()
        return ""


@dataclass
class Cluster:
    signature: str
    level: str
    count: int
    first: str
    last: str
    sample: Event
    suspect_file: str | None


def parse(text: str) -> list[Event]:
    events: list[Event] = []
    for raw in text.splitlines():
        m = LINE.match(raw)
        if m:
            events.append(Event(m[1], m[2], m[3], m[4]))
        elif events and raw.strip():
            events[-1].trace.append(raw)
    return events


def _normalise(s: str) -> str:
    s = re.sub(r"0x[0-9a-fA-F]+", "HEX", s)
    s = re.sub(r"'[^']*'|\"[^\"]*\"", "S", s)
    s = re.sub(r"-?\d+(?:\.\d+)?", "N", s)
    return s.strip()


def signature(ev: Event) -> str:
    if ev.trace:
        return _normalise(ev.exception_line)
    return _normalise(f"{ev.logger} {ev.msg}")


def suspect_file(ev: Event) -> str | None:
    """Deepest traceback frame that lives in the service's own src/ tree."""
    for path, _line, _fn in reversed(ev.frames):
        if "src/" in path:
            return "src/" + path.split("src/", 1)[1]
    return None


def clusters(events: list[Event], min_level: str = "WARNING") -> list[Cluster]:
    groups: dict[str, list[Event]] = {}
    for ev in events:
        if LEVEL_RANK[ev.level] >= LEVEL_RANK[min_level]:
            groups.setdefault(signature(ev), []).append(ev)
    out = []
    for sig, evs in groups.items():
        top = max(evs, key=lambda e: LEVEL_RANK[e.level])
        out.append(Cluster(sig, top.level, len(evs), evs[0].ts, evs[-1].ts, evs[0], suspect_file(evs[0])))
    out.sort(key=lambda c: (-LEVEL_RANK[c.level], -c.count))
    return out


def summarise(cls: list[Cluster], limit: int = 4) -> str:
    lines = []
    for i, c in enumerate(cls[:limit], 1):
        lines.append(f"[{i}] {c.level} x{c.count}  first={c.first}  last={c.last}")
        lines.append(f"    signature: {c.signature}")
        if c.suspect_file:
            lines.append(f"    deepest frame in service code: {c.suspect_file}")
        lines.append("    sample: " + c.sample.msg.splitlines()[0])
        for t in c.sample.trace:
            lines.append("      " + t)
    return "\n".join(lines)
