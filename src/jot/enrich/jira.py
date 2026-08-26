"""Jira. Read only in v1. No base class: three providers do not need one."""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request

from ..config import Config


def _auth_header() -> str | None:
    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("JIRA_TOKEN")
    if not email or not token:
        return None
    raw = f"{email}:{token}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def fetch_issue(cfg: Config, key: str) -> dict | None:
    """Return {"title": str, "status": str, "url": str} or None if unavailable."""
    auth = _auth_header()
    if not cfg.jira_base or not auth:
        return None

    base = cfg.jira_base.rstrip("/")
    url = f"{base}/rest/api/3/issue/{key}?fields=summary,status"
    req = urllib.request.Request(
        url, headers={"Authorization": auth, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    fields = data.get("fields", {})
    return {
        "title": fields.get("summary", ""),
        "status": fields.get("status", {}).get("name", ""),
        "url": f"{base}/browse/{key}",
    }


def fetch_project_keys(cfg: Config) -> list[str]:
    """Used once by `jot sync` to write project_keys into config.toml.

    GET {base}/rest/api/3/project/search, paginated. Returns [] if
    unconfigured or the request fails; callers treat that as "nothing to write".
    """
    auth = _auth_header()
    if not cfg.jira_base or not auth:
        return []

    base = cfg.jira_base.rstrip("/")
    keys: list[str] = []
    start_at = 0
    while True:
        url = f"{base}/rest/api/3/project/search?startAt={start_at}&maxResults=50"
        req = urllib.request.Request(
            url, headers={"Authorization": auth, "Accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return keys

        keys.extend(project["key"] for project in data.get("values", []))
        if data.get("isLast", True):
            break
        start_at += len(data.get("values", []))

    return keys
