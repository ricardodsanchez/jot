"""Confluence. Read only, by explicit decision. Nothing is ever written back."""

from __future__ import annotations

import os
import re

from ..config import Config

_PAGE_ID = re.compile(r"pageId=(\d+)")


def fetch_page(cfg: Config, url: str) -> dict | None:
    """Resolve a pasted page URL to {"title": str, "url": str}.

    A wall of ?pageId= links should render as readable titles.
    TODO: GET /wiki/api/v2/pages/{id}?body-format=none
    """
    if not os.environ.get("CONFLUENCE_TOKEN"):
        return None
    return None


def page_id(url: str) -> str | None:
    match = _PAGE_ID.search(url)
    if match:
        return match.group(1)
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    return tail if tail.isdigit() else None
