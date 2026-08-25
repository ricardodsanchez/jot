"""GitHub. Activity for standup, plus issue and PR titles."""

from __future__ import annotations

import datetime as dt
import os

from ..config import Config

BOT_SUFFIXES = ("[bot]", "-bot")


def fetch_issue(cfg: Config, key: str) -> dict | None:
    """key is "owner/repo#123". Returns {"title", "state", "url"} or None.

    TODO: GET /repos/{owner}/{repo}/issues/{number}
    """
    if not os.environ.get("GITHUB_TOKEN"):
        return None
    return None


def activity(cfg: Config, start: dt.date, end: dt.date) -> list[dict]:
    """Your PRs, reviews, and merges in the window.

    Returns [{"kind", "title", "url", "repo", "date"}]. Empty when unconfigured.
    Filtered by cfg.github_user, cfg.github_repos, and cfg.exclude_bots.

    TODO: one GraphQL query against search(type: ISSUE) with author:{user}
    and updated:{start}..{end}, plus a contributionsCollection for reviews.
    """
    if not cfg.github_user or not os.environ.get("GITHUB_TOKEN"):
        return []
    return []


def is_bot(login: str) -> bool:
    return any(login.endswith(suffix) for suffix in BOT_SUFFIXES)
