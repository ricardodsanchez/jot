"""Config resolution. Zero config must work: every value here has a default."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DIR = Path.home() / "worklog"


@dataclass
class Config:
    root: Path
    editor: str = ""
    # Jira project keys, e.g. ["PROJ", "INFRA"]. Empty means fall back to the
    # generic pattern in refs.py, which is noisier.
    project_keys: list[str] = field(default_factory=list)
    jira_base: str = ""
    github_user: str = ""
    github_default_repo: str = ""
    github_repos: list[str] = field(default_factory=list)  # empty means all
    exclude_bots: bool = True
    cache_ttl_hours: int = 12

    @property
    def daily_dir(self) -> Path:
        return self.root / "daily"

    @property
    def cache_path(self) -> Path:
        return self.root / ".cache" / "refs.json"

    @property
    def config_path(self) -> Path:
        return self.root / "config.toml"


def _load_dotenv(root: Path) -> None:
    """Minimal .env reader. Existing environment always wins."""
    path = root / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def load() -> Config:
    root = Path(os.environ.get("WORKLOG_DIR", DEFAULT_DIR)).expanduser()
    _load_dotenv(root)

    cfg = Config(root=root)
    path = root / "config.toml"
    if path.exists():
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        cfg.editor = data.get("editor", "")
        cfg.cache_ttl_hours = data.get("cache_ttl_hours", cfg.cache_ttl_hours)

        jira = data.get("jira", {})
        cfg.project_keys = jira.get("project_keys", [])
        cfg.jira_base = jira.get("base_url", "")

        gh = data.get("github", {})
        cfg.github_user = gh.get("username", "")
        cfg.github_default_repo = gh.get("default_repo", "")
        cfg.github_repos = gh.get("repos", [])
        cfg.exclude_bots = gh.get("exclude_bots", True)

    if not cfg.editor:
        cfg.editor = os.environ.get("EDITOR", "code -r")
    return cfg


def _toml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _toml_list(values: list[str]) -> str:
    return "[" + ", ".join(_toml_str(v) for v in values) + "]"


def save(cfg: Config) -> None:
    """Rewrite config.toml from cfg. Only jira/github sections are managed here;
    round-tripping through tomllib would drop comments, so we regenerate whole."""
    lines = []
    if cfg.editor:
        lines.append(f"editor = {_toml_str(cfg.editor)}")
    if cfg.cache_ttl_hours:
        lines.append(f"cache_ttl_hours = {cfg.cache_ttl_hours}")
    lines.append("")
    lines.append("[jira]")
    lines.append(f"project_keys = {_toml_list(cfg.project_keys)}")
    if cfg.jira_base:
        lines.append(f"base_url = {_toml_str(cfg.jira_base)}")
    lines.append("")
    lines.append("[github]")
    if cfg.github_user:
        lines.append(f"username = {_toml_str(cfg.github_user)}")
    if cfg.github_default_repo:
        lines.append(f"default_repo = {_toml_str(cfg.github_default_repo)}")
    lines.append(f"repos = {_toml_list(cfg.github_repos)}")
    lines.append(f"exclude_bots = {str(cfg.exclude_bots).lower()}")

    cfg.root.mkdir(parents=True, exist_ok=True)
    cfg.config_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
