"""The markdown files are the only source of truth.

This module knows nothing about Jira, GitHub, or output formats.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path

from .config import Config

PARKING = "- "
_ENTRY = re.compile(r"^\s*[-*]\s*(?:(\d{2}:\d{2})\s+)?(.*)$")


@dataclass
class Entry:
    date: dt.date
    time: str | None
    text: str


def path_for(cfg: Config, day: dt.date) -> Path:
    return cfg.daily_dir / f"{day.isoformat()}.md"


def ensure_day(cfg: Config, day: dt.date) -> Path:
    """Create the day's file if missing. Idempotent, never prompts.

    This is the whole point of the tool: there is no morning ritual.
    """
    path = path_for(cfg, day)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {day.isoformat()}\n\n{PARKING}\n", encoding="utf-8")
    return path


def append(cfg: Config, day: dt.date, text: str, now: dt.datetime | None = None) -> str:
    """Append a timestamped bullet. Returns the line as written."""
    path = ensure_day(cfg, day)
    stamp = (now or dt.datetime.now()).strftime("%H:%M")
    line = f"- {stamp} {text.strip()}"

    lines = path.read_text(encoding="utf-8").splitlines()
    while lines and _is_blank_entry(lines[-1]):
        lines.pop()
    if len(lines) == 1 and lines[0].startswith("#"):
        lines.append("")  # keep the blank line under the heading
    lines.append(line)
    lines.append(PARKING)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return line


def _is_blank_entry(line: str) -> bool:
    """Empty bullets are cursor parking spots, not content."""
    stripped = line.strip()
    return stripped in ("", "-", "*", "-", PARKING.strip())


def parse_day(cfg: Config, day: dt.date) -> list[Entry]:
    path = path_for(cfg, day)
    if not path.exists():
        return []

    entries: list[Entry] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.startswith("#") or _is_blank_entry(raw):
            continue
        match = _ENTRY.match(raw)
        if match:
            time, text = match.groups()
            if text.strip():
                entries.append(Entry(day, time, text.strip()))
        elif raw.strip() and entries:
            # Continuation of a wrapped bullet.
            entries[-1].text += " " + raw.strip()
    return entries


def days_in_range(cfg: Config, start: dt.date, end: dt.date) -> list[dt.date]:
    if not cfg.daily_dir.exists():
        return []
    found = []
    for path in sorted(cfg.daily_dir.glob("*.md")):
        try:
            day = dt.date.fromisoformat(path.stem)
        except ValueError:
            continue
        if start <= day <= end:
            found.append(day)
    return found


def entries_in_range(cfg: Config, start: dt.date, end: dt.date) -> list[Entry]:
    out: list[Entry] = []
    for day in days_in_range(cfg, start, end):
        out.extend(parse_day(cfg, day))
    return out


def previous_workday(day: dt.date) -> dt.date:
    """Monday reaches back to Friday."""
    delta = 3 if day.weekday() == 0 else 1
    return day - dt.timedelta(days=delta)
