"""Jira. Read only in v1. No base class: three providers do not need one."""

from __future__ import annotations

import os

from ..config import Config


def fetch_issue(cfg: Config, key: str) -> dict | None:
    """Return {"title": str, "status": str, "url": str} or None if unavailable.

    TODO: GET {base}/rest/api/3/issue/{key}?fields=summary,status
    Auth: basic, email plus JIRA_TOKEN from .env.
    """
    if not cfg.jira_base or not os.environ.get("JIRA_TOKEN"):
        return None
    return None


def fetch_project_keys(cfg: Config) -> list[str]:
    """Used once by `jot sync` to write project_keys into config.toml.

    TODO: GET {base}/rest/api/3/project/search
    """
    return []
