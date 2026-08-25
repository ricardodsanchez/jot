import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from jot import refs, render, standup, store
from jot.config import Config


def make_cfg(tmp):
    return Config(root=tmp, project_keys=["PROJ"], github_default_repo="acme/api")


def test_day_is_created_without_ritual(tmp_path):
    cfg = make_cfg(tmp_path)
    day = dt.date(2026, 8, 24)
    path = store.ensure_day(cfg, day)
    assert path.read_text().startswith("# 2026-08-24")
    store.ensure_day(cfg, day)  # idempotent
    assert path.read_text().count("# 2026-08-24") == 1


def test_append_keeps_one_parking_bullet(tmp_path):
    cfg = make_cfg(tmp_path)
    day = dt.date(2026, 8, 24)
    store.append(cfg, day, "sprint planning", dt.datetime(2026, 8, 24, 9, 5))
    store.append(cfg, day, "PROJ-412 blocked on infra", dt.datetime(2026, 8, 24, 14, 32))
    text = store.path_for(cfg, day).read_text()
    assert "- 09:05 sprint planning" in text
    assert text.rstrip().endswith("-")
    entries = store.parse_day(cfg, day)
    assert len(entries) == 2
    assert entries[1].time == "14:32"


def test_refs_ignore_false_positives(tmp_path):
    cfg = make_cfg(tmp_path)
    found = refs.find(cfg, "PROJ-412 uses UTF-8 and COVID-19 data, see #41")
    keys = {r.key for r in found}
    assert "PROJ-412" in keys
    assert "UTF-8" not in keys
    assert "acme/api#41" in keys


def test_slack_render(tmp_path):
    out = render.to("# Standup\n- **PROJ-412** [link](http://x)", "slack")
    assert "*Standup*" in out
    assert "*PROJ-412*" in out
    assert "<http://x|link>" in out
    assert "#" not in out


def test_standup_groups_and_catches_all(tmp_path):
    cfg = make_cfg(tmp_path)
    day = dt.date(2026, 8, 24)
    store.append(cfg, day, "sprint planning", dt.datetime(2026, 8, 24, 9, 0))
    store.append(cfg, day, "PROJ-412 toggle scheduled", dt.datetime(2026, 8, 24, 10, 0))
    out = standup.build(cfg, day, day)
    assert "**PROJ-412**" in out
    assert "sprint planning" in out
    assert "Also" in out


def test_monday_reaches_back_to_friday():
    assert store.previous_workday(dt.date(2026, 8, 24)).weekday() == 4
