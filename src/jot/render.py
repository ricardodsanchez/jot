"""One function, several targets. This is the unglamorous daily win."""

from __future__ import annotations

import re

TARGETS = ("md", "slack", "jira", "term")

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)([^*]+?)(?<!\s)\*(?![\w*])")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_CODE_FENCE = re.compile(r"^```")


def to(text: str, target: str) -> str:
    if target in ("md", "term"):
        return text
    if target == "slack":
        return _slack(text)
    if target == "jira":
        return _jira(text)
    raise ValueError(f"unknown target: {target}")


def _by_line(text: str, fn) -> str:
    out, in_code = [], False
    for line in text.splitlines():
        if _CODE_FENCE.match(line):
            in_code = not in_code
            out.append(line)
            continue
        out.append(line if in_code else fn(line))
    return "\n".join(out)


def _slack(text: str) -> str:
    """Slack mrkdwn: single asterisk bold, no headings, no tables."""

    def line(raw: str) -> str:
        heading = _HEADING.match(raw)
        if heading:
            raw = f"**{heading.group(2)}**"
        raw = _LINK.sub(r"<\2|\1>", raw)
        raw = _ITALIC.sub(r"_\1_", raw)
        raw = _BOLD.sub(r"*\1*", raw)
        raw = re.sub(r"^(\s*)[-*]\s+", r"\1• ", raw)
        return raw

    return _by_line(text, line)


def _jira(text: str) -> str:
    """Jira wiki markup."""

    def line(raw: str) -> str:
        heading = _HEADING.match(raw)
        if heading:
            level = len(heading.group(1))
            return f"h{level}. {heading.group(2)}"
        raw = _LINK.sub(r"[\1|\2]", raw)
        raw = _BOLD.sub(r"*\1*", raw)
        raw = re.sub(r"^(\s*)-\s+", r"\1* ", raw)
        return raw

    return _by_line(text, line)


def copy_to_clipboard(text: str) -> bool:
    """Best effort. Returns False rather than failing the command."""
    import shutil
    import subprocess

    candidates = [
        ["pbcopy"],
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["clip.exe"],
    ]
    for cmd in candidates:
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=text.encode("utf-8"), check=True)
                return True
            except (subprocess.SubprocessError, OSError):
                continue
    return False
