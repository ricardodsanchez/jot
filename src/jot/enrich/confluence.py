"""Confluence. Read only, by explicit decision. Nothing is ever written back."""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request

from ..config import Config

_PAGE_ID = re.compile(r"pageId=(\d+)")


def fetch_page(cfg: Config, url: str) -> dict | None:
    """Resolve a pasted page URL to {"title": str, "url": str}.

    A wall of ?pageId= links should render as readable titles. Confluence
    Cloud shares its Atlassian site with Jira, so cfg.jira_base doubles as
    the Confluence base; auth is the same email, paired with a separate
    CONFLUENCE_TOKEN since the two products can use different API tokens.
    """
    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("CONFLUENCE_TOKEN")
    if not cfg.jira_base or not email or not token:
        return None

    pid = page_id(url)
    if not pid:
        return None

    base = cfg.jira_base.rstrip("/")
    raw = f"{email}:{token}".encode("utf-8")
    auth = "Basic " + base64.b64encode(raw).decode("ascii")
    api_url = f"{base}/wiki/api/v2/pages/{pid}?body-format=none"
    req = urllib.request.Request(
        api_url, headers={"Authorization": auth, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    return {"title": data.get("title", ""), "url": url}


def page_id(url: str) -> str | None:
    match = _PAGE_ID.search(url)
    if match:
        return match.group(1)
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    return tail if tail.isdigit() else None
