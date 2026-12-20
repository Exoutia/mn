import subprocess
from datetime import date
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from mn import journal
from mn.cli import app
from mn.config import AppConfig
from mn.journal import (
    open_or_print,
    write_monthly_note,
    write_todays_note,
    write_weekly_note,
    write_yearly_note,
)

runner = CliRunner()


def _make_config(tmp_path: Path) -> AppConfig:
    notes_dir = tmp_path / "notes"
    journal_dir = notes_dir / "journal"
    return AppConfig(
        notes_dir=notes_dir,
        journal_dir=journal_dir,
        daily_notes=journal_dir / "daily",
        weekly_notes=journal_dir / "weekly",
        monthly_notes=journal_dir / "monthly",
        yearly_notes=journal_dir / "yearly",
    )


def _parse_frontmatter(path: Path) -> tuple[dict, str]:
    parts = path.read_text(encoding="utf-8").split("---")
    return yaml.safe_load(parts[1]), parts[2]


@pytest.fixture
def patched_editor(monkeypatch):
    opened: list[list[str]] = []

    def fake_run(cmd, check=False):
        opened.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(journal, "get_editor_cmd", lambda: ["nvim"])
    monkeypatch.setattr(journal.subprocess, "run", fake_run)
    monkeypatch.setattr(subprocess, "run", fake_run)
    return opened


@pytest.fixture
def cli_workspace(tmp_path: Path, monkeypatch, patched_editor):
    config_dir = tmp_path / "config"
    notes_dir = tmp_path / "notes"
    journal_dir_name = "journal"
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))

    init_res = runner.invoke(
        app,
        ["init"],
        input=f"{notes_dir}\n{journal_dir_name}\n",
    )
    assert init_res.exit_code == 0, init_res.output

    config = AppConfig(
        notes_dir=notes_dir,
        journal_dir=notes_dir / journal_dir_name,
        daily_notes=notes_dir / journal_dir_name / "daily",
        weekly_notes=notes_dir / journal_dir_name / "weekly",
        monthly_notes=notes_dir / journal_dir_name / "monthly",
        yearly_notes=notes_dir / journal_dir_name / "yearly",
    )
    return config, patched_editor


def test_open_or_print_no_open_and_editor(tmp_path: Path, monkeypatch, capsys):
    note_file = tmp_path / "sample.md"
    note_file.write_text("# Sample\n", encoding="utf-8")

    calls: list[list[str]] = []

    def fake_run(cmd, check=False):
        calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(journal, "get_editor_cmd", lambda: ["code", "--wait"])
    monkeypatch.setattr(journal.subprocess, "run", fake_run)

    open_or_print(note_file, no_open=True)
    captured = capsys.readouterr()
    assert str(note_file) in captured.out
    assert calls == []

    open_or_print(note_file, no_open=False)
    assert calls == [["code", "--wait", str(note_file)]]


def test_write_todays_note_creates_and_preserves(tmp_path: Path, patched_editor):
    config = _make_config(tmp_path)
    today = date.today()
    expected = (
        config.daily_notes
        / str(today.year)
        / str(today.month)
        / f"{today.isoformat()}.md"
    )

    created = write_todays_note(
        config,
        link=["https://example.com"],
        alias=["log"],
        meta=["mood=focused"],
        no_open=False,
    )
    assert created == expected
    assert expected.exists()
    assert patched_editor == [["nvim", str(expected)]]

    meta, _ = _parse_frontmatter(expected)
    assert meta["title"] == today.isoformat()
    assert meta["tags"] == ["daily"]
    assert meta["status"] == "active"
    assert meta["links"] == ["https://example.com"]
    assert meta["mood"] == "focused"
    assert "log" in meta["alias"]
    assert today.strftime("%d %b, %Y") in meta["alias"]

    expected.write_text(
        expected.read_text(encoding="utf-8") + "\n- [ ] keep me\n",
        encoding="utf-8",
    )
    write_todays_note(config, meta=["mood=changed"], no_open=True)
    meta_after, body_after = _parse_frontmatter(expected)
    assert meta_after["mood"] == "focused"
    assert "- [ ] keep me" in body_after


def test_write_weekly_note_creates_and_deduplicates_aliases(
    tmp_path: Path, patched_editor
):
    config = _make_config(tmp_path)
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    expected = config.weekly_notes / str(iso_year) / f"{iso_year}-W{iso_week:02d}.md"
    default_alias = f"Week {iso_week}, {iso_year}"

    created = write_weekly_note(
        config,
        alias=["sprint", default_alias],
        meta=["focus=core"],
        no_open=True,
    )
    assert created == expected
    assert expected.exists()
    assert patched_editor == []

    meta, _ = _parse_frontmatter(expected)
    assert meta["title"] == f"{iso_year}-W{iso_week:02d}"
    assert meta["tags"] == ["weekly"]
    assert meta["focus"] == "core"
    assert meta["alias"].count(default_alias) == 1
    assert "sprint" in meta["alias"]


def test_write_monthly_and_yearly_notes(tmp_path: Path, patched_editor):
    config = _make_config(tmp_path)
    today = date.today()

    expected_month = (
        config.monthly_notes / str(today.year) / f"{today.year}-{today.month:02d}.md"
    )
    created_month = write_monthly_note(config, no_open=True)
    assert created_month == expected_month
    assert expected_month.exists()

    month_meta, _ = _parse_frontmatter(expected_month)
    assert month_meta["tags"] == ["monthly"]
    assert today.strftime("%B %Y") in month_meta["alias"]

    expected_year = config.yearly_notes / f"{today.year}.md"
    created_year = write_yearly_note(config, meta=["theme=shipping"], no_open=False)
    assert created_year == expected_year
    assert expected_year.exists()
    assert patched_editor == [["nvim", str(expected_year)]]

    year_meta, _ = _parse_frontmatter(expected_year)
    assert year_meta["tags"] == ["yearly"]
    assert year_meta["theme"] == "shipping"
    assert f"Year {today.year}" in year_meta["alias"]


def test_cli_journal_commands_today_week_month_year(cli_workspace):
    config, opened = cli_workspace
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()

    for args, expected_path in [
        (
            ["today", "--no-open"],
            config.daily_notes
            / str(today.year)
            / str(today.month)
            / f"{today.isoformat()}.md",
        ),
        (
            ["week", "--no-open"],
            config.weekly_notes / str(iso_year) / f"{iso_year}-W{iso_week:02d}.md",
        ),
        (
            ["month", "--no-open"],
            config.monthly_notes
            / str(today.year)
            / f"{today.year}-{today.month:02d}.md",
        ),
        (
            ["year", "--no-open"],
            config.yearly_notes / f"{today.year}.md",
        ),
    ]:
        res = runner.invoke(app, args)
        assert res.exit_code == 0, res.output
        assert expected_path.exists()
        assert str(expected_path) in res.output

    assert opened == []
