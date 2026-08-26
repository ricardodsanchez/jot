"""GitHub. Activity for standup, plus issue and PR titles."""

from __future__ import annotations

import datetime as dt
import json
import os
import urllib.error
import urllib.request

from ..config import Config

BOT_SUFFIXES = ("[bot]", "-bot")


def fetch_repos(cfg: Config) -> list[str]:
    """Used once by `jot sync` to write github.repos into config.toml.

    GET /user/repos, paginated, filtered to non-archived non-forks. Returns
    [] if unconfigured or the request fails; callers treat that as "nothing
    to write".
    """
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return []

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    names: list[str] = []
    page = 1
    while True:
        url = (
            "https://api.github.com/user/repos"
            f"?affiliation=owner,collaborator&per_page=100&page={page}"
        )
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                repos = json.loads(resp.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return names

        if not repos:
            break
        names.extend(
            repo["full_name"] for repo in repos if not repo["archived"] and not repo["fork"]
        )
        if len(repos) < 100:
            break
        page += 1

    return names


def fetch_issue(cfg: Config, key: str) -> dict | None:
    """key is "owner/repo#123". Returns {"title", "state", "url"} or None."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    try:
        repo, number = key.rsplit("#", 1)
        owner, name = repo.split("/", 1)
    except ValueError:
        return None

    url = f"https://api.github.com/repos/{owner}/{name}/issues/{number}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    return {
        "title": data.get("title", ""),
        "state": data.get("state", ""),
        "url": data.get("html_url", ""),
    }


_ACTIVITY_QUERY = """
query($search: String!, $login: String!, $from: DateTime!, $to: DateTime!) {
  search(type: ISSUE, query: $search, first: 50) {
    nodes {
      ... on PullRequest {
        title
        url
        merged
        updatedAt
        repository { nameWithOwner }
        author { login }
      }
    }
  }
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      pullRequestReviewContributions(first: 50) {
        nodes {
          occurredAt
          pullRequest {
            title
            url
            repository { nameWithOwner }
            author { login }
          }
        }
      }
    }
  }
}
"""


def activity(cfg: Config, start: dt.date, end: dt.date) -> list[dict]:
    """Your PRs, reviews, and merges in the window.

    Returns [{"kind", "title", "url", "repo", "date"}]. Empty when unconfigured.
    Filtered by cfg.github_user, cfg.github_repos, and cfg.exclude_bots.
    """
    token = os.environ.get("GITHUB_TOKEN")
    if not cfg.github_user or not token:
        return []

    variables = {
        "search": f"author:{cfg.github_user} type:pr updated:{start.isoformat()}..{end.isoformat()}",
        "login": cfg.github_user,
        "from": f"{start.isoformat()}T00:00:00Z",
        "to": f"{end.isoformat()}T23:59:59Z",
    }
    body = json.dumps({"query": _ACTIVITY_QUERY, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []

    data = payload.get("data") or {}
    allowed_repos = set(cfg.github_repos)

    def allowed(repo: str, login: str) -> bool:
        if allowed_repos and repo not in allowed_repos:
            return False
        if cfg.exclude_bots and is_bot(login):
            return False
        return True

    items: list[dict] = []
    for node in data.get("search", {}).get("nodes", []):
        if not node:
            continue
        repo = node.get("repository", {}).get("nameWithOwner", "")
        login = (node.get("author") or {}).get("login", "")
        if not allowed(repo, login):
            continue
        items.append(
            {
                "kind": "merged" if node.get("merged") else "opened",
                "title": node.get("title", ""),
                "url": node.get("url", ""),
                "repo": repo,
                "date": node.get("updatedAt", ""),
            }
        )

    reviews = (
        data.get("user", {})
        .get("contributionsCollection", {})
        .get("pullRequestReviewContributions", {})
        .get("nodes", [])
    )
    for node in reviews:
        pr = node.get("pullRequest") or {}
        repo = pr.get("repository", {}).get("nameWithOwner", "")
        login = (pr.get("author") or {}).get("login", "")
        if not allowed(repo, login):
            continue
        items.append(
            {
                "kind": "reviewed",
                "title": pr.get("title", ""),
                "url": pr.get("url", ""),
                "repo": repo,
                "date": node.get("occurredAt", ""),
            }
        )

    return items


def is_bot(login: str) -> bool:
    return any(login.endswith(suffix) for suffix in BOT_SUFFIXES)
