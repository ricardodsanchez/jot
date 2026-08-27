"""Command surface.

If the first argument is not a known subcommand, it is note text. That single
rule is why capture costs nothing, which is why it gets used.
"""

from __future__ import annotations

import argparse
import datetime as dt
import shlex
import shutil
import subprocess
import sys

from . import enrich, refs, render, standup, store
from .config import Config, load, save
from .enrich import github, jira

SUBCOMMANDS = {"standup", "show", "ticket", "sync", "open", "path", "help"}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cfg = load()

    if not argv:
        return cmd_open(cfg)

    head = argv[0]
    if head in ("-h", "--help"):
        return cmd_help()
    if head not in SUBCOMMANDS and not head.startswith("-"):
        return cmd_capture(cfg, " ".join(argv))

    parser = argparse.ArgumentParser(prog="jot", add_help=False)
    sub = parser.add_subparsers(dest="cmd")

    p_standup = sub.add_parser("standup")
    p_standup.add_argument("--since", default="today")
    p_standup.add_argument("--to", default="md", choices=render.TARGETS)
    p_standup.add_argument("--fresh", action="store_true")
    p_standup.add_argument("--no-copy", action="store_true")

    p_show = sub.add_parser("show")
    p_show.add_argument("date", nargs="?", default="today")
    p_show.add_argument("--to", default="term", choices=render.TARGETS)

    p_ticket = sub.add_parser("ticket")
    p_ticket.add_argument("key")

    sub.add_parser("sync")
    sub.add_parser("open")
    sub.add_parser("path")
    sub.add_parser("help")

    args = parser.parse_args(argv)
    if args.cmd == "standup":
        return cmd_standup(cfg, args)
    if args.cmd == "show":
        return cmd_show(cfg, args)
    if args.cmd == "ticket":
        return cmd_ticket(cfg, args.key)
    if args.cmd == "sync":
        return cmd_sync(cfg)
    if args.cmd == "path":
        print(store.ensure_day(cfg, dt.date.today()))
        return 0
    if args.cmd == "help":
        return cmd_help()
    return cmd_open(cfg)


def cmd_capture(cfg: Config, text: str) -> int:
    text = text.strip()
    if not text:
        print("nothing to capture", file=sys.stderr)
        return 2
    today = dt.date.today()
    for entry in store.parse_day(cfg, today):
        if entry.text == text:
            print(f"already logged at {entry.time}: {text}", file=sys.stderr)
            return 1
    line = store.append(cfg, today, text)
    found = refs.find(cfg, text)
    meta = enrich.resolve(cfg, found) if found else {}

    note = ""
    if found:
        parts = []
        for ref in found:
            status = meta.get(ref.key, {}).get("status")
            parts.append(f"{ref.key} ({status})" if status else ref.key)
        note = "  " + ", ".join(parts)
    print(f"\u2192 {line[2:]}{note}")
    return 0


def cmd_open(cfg: Config) -> int:
    path = store.ensure_day(cfg, dt.date.today())
    parts = shlex.split(cfg.editor)
    resolved = shutil.which(parts[0]) or parts[0]
    try:
        subprocess.run([resolved, *parts[1:], str(path)], check=False)
    except OSError as err:
        print(f"could not launch editor ({cfg.editor}): {err}", file=sys.stderr)
        print(path)
        return 1
    return 0


def cmd_show(cfg: Config, args) -> int:
    day = _parse_date(args.date)
    path = store.path_for(cfg, day)
    if not path.exists():
        print(f"no notes for {day}")
        return 0
    print(render.to(path.read_text(encoding="utf-8"), args.to))
    return 0


def cmd_ticket(cfg: Config, key: str) -> int:
    """Derived view. Ticket files are never stored, only scanned."""
    key = key.strip().upper()
    if not key:
        print("usage: jot ticket <KEY>", file=sys.stderr)
        return 2

    pattern = refs.key_pattern(key)
    hits = []
    for path in sorted(cfg.daily_dir.glob("*.md")) if cfg.daily_dir.exists() else []:
        try:
            day = dt.date.fromisoformat(path.stem)
        except ValueError:
            continue
        for entry in store.parse_day(cfg, day):
            if pattern.search(entry.text.upper()):
                hits.append(entry)

    if not hits:
        print(f"no mentions of {key}")
        return 0
    print(f"# {key}\n")
    for entry in hits:
        stamp = f"{entry.date} {entry.time}" if entry.time else str(entry.date)
        print(f"- {stamp}  {entry.text}")
    return 0


def cmd_sync(cfg: Config) -> int:
    """Warm the cache ahead of time. Same work `show` does lazily."""
    today = dt.date.today()
    start = today - dt.timedelta(days=14)
    found: list[refs.Ref] = []
    for entry in store.entries_in_range(cfg, start, today):
        found.extend(refs.find(cfg, entry.text))
    resolved = enrich.resolve(cfg, found, fresh=True)
    print(f"{len(found)} references seen, {len(resolved)} resolved")
    if not resolved and found:
        print("no credentials configured, references will render raw")

    changed = []
    project_keys = jira.fetch_project_keys(cfg)
    if project_keys and project_keys != cfg.project_keys:
        cfg.project_keys = project_keys
        changed.append(f"jira: {len(project_keys)} project keys")

    repos = github.fetch_repos(cfg)
    if repos and repos != cfg.github_repos:
        cfg.github_repos = repos
        changed.append(f"github: {len(repos)} repos")

    if changed:
        save(cfg)
        print("config.toml updated: " + ", ".join(changed))
    return 0


def cmd_standup(cfg: Config, args) -> int:
    today = dt.date.today()
    start = _parse_since(args.since, today)
    text = standup.build(cfg, start, today, fresh=args.fresh)
    out = render.to(text, args.to)
    print(out)
    if not args.no_copy and render.copy_to_clipboard(out):
        print("(copied)", file=sys.stderr)
    return 0


def _fromisoformat_or_exit(value: str, hint: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise SystemExit(f"invalid date: {value!r} (use YYYY-MM-DD{hint})")


def _parse_date(value: str) -> dt.date:
    today = dt.date.today()
    if value in ("today", "t"):
        return today
    if value == "yesterday":
        return store.previous_workday(today)
    return _fromisoformat_or_exit(value, ", today, or yesterday")


def _parse_since(value: str, today: dt.date) -> dt.date:
    if value == "yesterday":
        return store.previous_workday(today)
    if value == "today":
        return today
    if value == "week":
        return today - dt.timedelta(days=today.weekday())
    if value.endswith("d") and value[:-1].isdigit():
        return today - dt.timedelta(days=int(value[:-1]))
    return _fromisoformat_or_exit(value, ", today, yesterday, week, or Nd")


def cmd_help() -> int:
    print(
        """jot - a low friction daily work log in plain markdown

  jot                        open today's note in your editor
  jot "text"                 append a timestamped line to today
  jot standup [--since today] [--to slack|jira|md] [--fresh]
  jot show [date] [--to ...]
  jot ticket PROJ-412        every line mentioning it, derived
  jot sync                   warm the enrichment cache
  jot path                   print today's file path

Notes live in $WORKLOG_DIR (default ~/worklog).
Anything that is not a subcommand is treated as note text."""
    )
    return 0
