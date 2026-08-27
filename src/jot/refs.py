"""Detect references in free prose. Structure is detected, never demanded."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .config import Config

# Things that look like Jira keys and are not. Only used when project_keys is
# empty; configure project_keys and this list stops mattering.
NOT_JIRA = {
    "UTF", "COVID", "ISO", "RFC", "SHA", "AES", "RSA", "HTTP", "IPV", "SIP",
    "MP", "H", "X", "AMD", "GPT", "PCI", "SOC",
}

_GENERIC_JIRA = re.compile(r"\b([A-Z][A-Z0-9]{1,9})-(\d+)\b")
_GH_QUALIFIED = re.compile(r"\b([\w.-]+/[\w.-]+)#(\d+)\b")
_GH_BARE = re.compile(r"(?<![\w/#])#(\d+)\b")
_CONFLUENCE = re.compile(r"https?://[\w.-]+/wiki/\S+", re.I)


@dataclass(frozen=True)
class Ref:
    kind: str  # "jira" | "github" | "confluence"
    key: str  # "PROJ-412" | "owner/repo#41" | full url
    raw: str


def jira_pattern(cfg: Config) -> re.Pattern[str]:
    if cfg.project_keys:
        keys = "|".join(re.escape(k) for k in cfg.project_keys)
        return re.compile(rf"\b({keys})-(\d+)\b")
    return _GENERIC_JIRA


def key_pattern(key: str) -> re.Pattern[str]:
    """Match `key` as a whole token, e.g. so PROJ-41 doesn't match inside PROJ-412."""
    return re.compile(rf"(?<![\w-]){re.escape(key)}(?![\w-])")


def find(cfg: Config, text: str) -> list[Ref]:
    refs: list[Ref] = []
    seen: set[str] = set()

    def add(kind: str, key: str, raw: str) -> None:
        if key not in seen:
            seen.add(key)
            refs.append(Ref(kind, key, raw))

    for match in jira_pattern(cfg).finditer(text):
        project = match.group(1)
        if not cfg.project_keys and project in NOT_JIRA:
            continue
        add("jira", match.group(0), match.group(0))

    for match in _GH_QUALIFIED.finditer(text):
        add("github", match.group(0), match.group(0))

    if cfg.github_default_repo:
        for match in _GH_BARE.finditer(text):
            key = f"{cfg.github_default_repo}#{match.group(1)}"
            add("github", key, match.group(0))

    for match in _CONFLUENCE.finditer(text):
        add("confluence", match.group(0), match.group(0))

    return refs
