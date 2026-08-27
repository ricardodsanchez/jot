import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from jot import cli, store
from jot.config import Config


def make_cfg(tmp):
    return Config(root=tmp, project_keys=["PROJ"], github_default_repo="acme/api")


def test_ticket_rejects_empty_key(tmp_path, capsys):
    cfg = make_cfg(tmp_path)
    day = dt.date(2026, 8, 24)
    store.append(cfg, day, "sprint planning", dt.datetime(2026, 8, 24, 9, 0))

    assert cli.cmd_ticket(cfg, "  ") == 2
    err = capsys.readouterr().err
    assert "usage:" in err


def test_ticket_uses_word_boundaries(tmp_path, capsys):
    cfg = make_cfg(tmp_path)
    day = dt.date(2026, 8, 24)
    store.append(cfg, day, "PROJ-412 rollout", dt.datetime(2026, 8, 24, 9, 0))
    store.append(cfg, day, "PROJ-41 unrelated", dt.datetime(2026, 8, 24, 9, 1))

    assert cli.cmd_ticket(cfg, "PROJ-41") == 0
    out = capsys.readouterr().out
    assert "PROJ-41 unrelated" in out
    assert "PROJ-412 rollout" not in out


def test_parse_date_rejects_garbage_instead_of_traceback():
    with pytest.raises(SystemExit, match="invalid date"):
        cli._parse_date("not-a-date")


def test_parse_since_rejects_garbage_instead_of_traceback():
    with pytest.raises(SystemExit, match="invalid date"):
        cli._parse_since("not-a-date", dt.date(2026, 8, 24))


def test_capture_rejects_blank_text(tmp_path, capsys):
    cfg = make_cfg(tmp_path)
    assert cli.cmd_capture(cfg, "   ") == 2
    assert "nothing to capture" in capsys.readouterr().err
    assert not (cfg.daily_dir).exists()


def test_capture_rejects_duplicate_of_todays_entry(tmp_path, capsys):
    cfg = make_cfg(tmp_path)
    today = dt.date.today()
    store.append(cfg, today, "TADA-4300")

    assert cli.cmd_capture(cfg, "TADA-4300") == 1
    err = capsys.readouterr().err
    assert "already logged" in err

    entries = store.parse_day(cfg, today)
    assert len(entries) == 1
