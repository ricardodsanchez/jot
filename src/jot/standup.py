"""Standup assembly.

Most notes carry no ticket reference, so the catch all is the common case,
not the fallback. It reads as a plain list, not as leftovers.
"""

from __future__ import annotations

import datetime as dt

from . import enrich, refs, store
from .config import Config
from .enrich import github


def build(cfg: Config, start: dt.date, end: dt.date, fresh: bool = False) -> str:
    entries = store.entries_in_range(cfg, start, end)
    all_refs: list[refs.Ref] = []
    per_entry: list[tuple[store.Entry, list[refs.Ref]]] = []

    for entry in entries:
        found = refs.find(cfg, entry.text)
        per_entry.append((entry, found))
        all_refs.extend(found)

    meta = enrich.resolve(cfg, all_refs, fresh=fresh)

    grouped: dict[str, list[store.Entry]] = {}
    loose: list[store.Entry] = []
    for entry, found in per_entry:
        tickets = [r.key for r in found if r.kind == "jira"]
        if tickets:
            grouped.setdefault(tickets[0], []).append(entry)
        else:
            loose.append(entry)

    lines: list[str] = []
    label = start.isoformat() if start == end else f"{start} to {end}"
    lines.append(f"**Standup {label}**")
    lines.append("")

    for key in sorted(grouped):
        info = meta.get(key, {})
        title = info.get("title")
        status = info.get("status")
        header = f"**{key}**"
        if title:
            header += f" {title}"
        if status:
            header += f" ({status}{' , stale' if info.get('stale') else ''})"
        lines.append(header)
        for entry in grouped[key]:
            text = entry.text
            if text.upper().startswith(key.upper()):
                stripped = text[len(key):].lstrip(" :-")
                text = stripped or text
            lines.append(f"- {text}")
        lines.append("")

    if loose:
        if grouped:
            lines.append("**Also**")
        for entry in loose:
            lines.append(f"- {entry.text}")
        lines.append("")

    activity = github.activity(cfg, start, end)
    if activity:
        lines.append("**GitHub**")
        for item in activity:
            lines.append(f"- {item['kind']}: [{item['title']}]({item['url']})")
        lines.append("")

    if not entries and not activity:
        lines.append("_Nothing recorded._")

    return "\n".join(lines).rstrip() + "\n"
