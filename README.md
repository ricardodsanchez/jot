# jot

A low friction daily work log in plain markdown. No web service, no database,
no editor. The files are the app.

## Install

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer.

```
uv tool install git+https://github.com/ricardodsanchez/jot
```

Or clone first:

```
git clone https://github.com/ricardodsanchez/jot
cd jot
uv tool install .
```

Run `uv tool install .` from the directory containing `pyproject.toml`, not
from `src/`. Confirm with `uv tool list` and then `jot help`.

If `jot` is not found afterward, the launcher is installed but not on PATH:

```
uv tool update-shell
```

Then open a new terminal, since PATH changes do not reach a running shell.

**Do not download the source files individually.** They must keep the `src/jot/`
and `src/jot/enrich/` layout or the package will not import, and the two
`__init__.py` files will overwrite each other in a flat folder. Clone the repo
or download the archive.

To run without installing:

```
# macOS and Linux
PYTHONPATH=src python -m jot help
# Windows
set PYTHONPATH=%CD%\src && python -m jot help
```

To upgrade or remove:

```
uv tool upgrade jot
uv tool uninstall jot
```

## Use

```
jot                      open today's note in your editor
jot "text"               append a timestamped line to today
jot standup --to slack   yesterday's notes, grouped, copied to clipboard
jot show 2026-08-20
jot ticket PROJ-412      every line mentioning it, derived on the fly
jot sync                 warm the enrichment cache
jot path                 print today's file path
```

There is no `jot new`. The day's file is created the moment you touch it, by
either entry point. That is the whole point.

Anything that is not a subcommand is note text, so capture costs one word of
typing. The one gotcha: `jot standup` is a command, `jot "standup went long"`
is a note. Quote when in doubt.

## Layout

```
$WORKLOG_DIR/            default ~/worklog
  daily/2026-08-24.md    the only files you edit
  .cache/refs.json       disposable, delete any time
  config.toml            optional
  .env                   optional, tokens
```

Notes are the only source of truth. Everything else is a cache.

## Config

Zero config works: it is a plain markdown notes tool out of the box. Every
integration is additive, and a missing token disables a feature rather than
failing a command.

```toml
editor = "code -r"
cache_ttl_hours = 12

[jira]
base_url = "https://acme.atlassian.net"
project_keys = ["PROJ", "INFRA"]   # avoids matching UTF-8 and COVID-19

[github]
username = "you"
default_repo = "acme/api"          # makes bare #41 resolve
exclude_bots = true
```

### Tokens (`.env`)

Create `$WORKLOG_DIR/.env` (default `~/worklog/.env`). It is a plain
`KEY=value` file, one per line; the existing shell environment always wins
over it. Nothing in this file is required — a missing token just disables
that integration.

```
JIRA_EMAIL=you@company.com
JIRA_TOKEN=your-atlassian-api-token
GITHUB_TOKEN=ghp_your-personal-access-token
CONFLUENCE_TOKEN=your-atlassian-api-token
```

- `JIRA_EMAIL` / `JIRA_TOKEN`: Basic auth against Jira Cloud. Create the
  token at https://id.atlassian.com/manage-profile/security/api-tokens.
  Used for `jot ticket`-style enrichment and by `jot sync` to populate
  `jira.project_keys`.
- `GITHUB_TOKEN`: used for issue/PR lookups, the `jot standup` GitHub
  activity section, and `jot sync` populating `github.repos`. A
  fine-grained personal access token scoped to just the repos you touch,
  with read-only Contents/Issues/Pull requests, is enough — this tool never
  writes to GitHub.
- `CONFLUENCE_TOKEN`: pairs with `JIRA_EMAIL` (same Atlassian site, same
  email, a token generated the same way) to resolve `?pageId=` links to
  page titles.

Run `jot sync` after adding tokens to warm the cache and, for Jira/GitHub,
write discovered project keys and repos into `config.toml`.

## Editor setup

`jot` never renders your notes for you. Point VS Code at the folder:

```
code $WORKLOG_DIR/worklog.code-workspace
```

with `"[markdown]": { "editor.wordWrap": "on" }` in the workspace settings and
the preview pinned to the side, so the layout restores every morning.

## Status

Working: capture, daily files, reference detection, derived ticket views,
standup, markdown and Slack and Jira renderers, Jira issue lookup, GitHub
issue/PR lookup and activity, Confluence page titles, and `jot sync`
auto-populating `jira.project_keys` and `github.repos`.

Every integration above degrades to `None` or `[]` when its token is
missing or the network call fails — nothing raises, the raw reference just
renders and the command still succeeds.

Deliberately absent: SQLite index, bidirectional sync, provider abstraction,
TUI, write back to Jira or Confluence, any editor.

## Tests

```
python -m pytest tests -q
```
