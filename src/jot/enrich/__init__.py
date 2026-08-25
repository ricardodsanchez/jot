"""Lazy, read time enrichment. Never blocks the user, never errors on offline.

A cache miss with no network renders the raw token and moves on.
"""

from __future__ import annotations

import datetime as dt
import json

from ..config import Config
from ..refs import Ref
from . import confluence, github, jira


def _load_cache(cfg: Config) -> dict:
    if not cfg.cache_path.exists():
        return {}
    try:
        return json.loads(cfg.cache_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _save_cache(cfg: Config, cache: dict) -> None:
    try:
        cfg.cache_path.parent.mkdir(parents=True, exist_ok=True)
        cfg.cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    except OSError:
        pass  # The cache is disposable. Never fail a command over it.


def _fresh(entry: dict, ttl_hours: int) -> bool:
    try:
        fetched = dt.datetime.fromisoformat(entry["fetched_at"])
    except (KeyError, ValueError):
        return False
    return dt.datetime.now() - fetched < dt.timedelta(hours=ttl_hours)


def resolve(cfg: Config, refs: list[Ref], fresh: bool = False) -> dict[str, dict]:
    """Return {ref.key: metadata}. Missing keys simply render raw."""
    cache = _load_cache(cfg)
    out: dict[str, dict] = {}
    dirty = False

    for ref in refs:
        cached = cache.get(ref.key)
        if cached and not fresh and _fresh(cached, cfg.cache_ttl_hours):
            out[ref.key] = cached
            continue

        fetched = _fetch(cfg, ref)
        if fetched is None:
            if cached:
                cached["stale"] = True
                out[ref.key] = cached
            continue

        fetched["fetched_at"] = dt.datetime.now().isoformat(timespec="seconds")
        cache[ref.key] = fetched
        out[ref.key] = fetched
        dirty = True

    if dirty:
        _save_cache(cfg, cache)
    return out


def _fetch(cfg: Config, ref: Ref) -> dict | None:
    try:
        if ref.kind == "jira":
            return jira.fetch_issue(cfg, ref.key)
        if ref.kind == "github":
            return github.fetch_issue(cfg, ref.key)
        if ref.kind == "confluence":
            return confluence.fetch_page(cfg, ref.key)
    except Exception:
        return None  # Offline is the normal case, not the error case.
    return None
