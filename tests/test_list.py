from pathlib import Path

import pytest
from typer.testing import CliRunner

from mn.cli import app
from mn.config import AppConfig

runner = CliRunner()


@pytest.fixture
def lists_workspace(tmp_path: Path, monkeypatch):
    """Creates an isolated workspace with notes and todos wired through mn config."""
    config_dir = tmp_path / "config"
    notes_dir = tmp_path / "notes"
    journal_dir = notes_dir / "journal"
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))

    config = AppConfig(
        notes_dir=notes_dir,
        journal_dir=journal_dir,
        daily_notes=journal_dir / "daily",
        weekly_notes=journal_dir / "weekly",
        monthly_notes=journal_dir / "monthly",
        yearly_notes=journal_dir / "yearly",
    )

    notes_dir.mkdir(parents=True, exist_ok=True)
    (notes_dir / "projects").mkdir(exist_ok=True)
    (notes_dir / ".hidden").mkdir(exist_ok=True)

    (notes_dir / "inbox.md").write_text(
        "- [ ] Buy milk\n- [x] Ship v1\n",
        encoding="utf-8",
    )
    (notes_dir / "projects" / "roadmap.md").write_text(
        "```python\n- [ ] ignore fenced task\n```\n* [ ] Write docs\n",
        encoding="utf-8",
    )
    (notes_dir / ".hidden" / "secret.md").write_text(
        "- [ ] Hidden task\n",
        encoding="utf-8",
    )

    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.toml").write_text(
        "\n".join(
            [
                f'notes_dir = "{config.notes_dir}"',
                f'journal_dir = "{config.journal_dir}"',
                f'daily_notes = "{config.daily_notes}"',
                f'weekly_notes = "{config.weekly_notes}"',
                f'monthly_notes = "{config.monthly_notes}"',
                f'yearly_notes = "{config.yearly_notes}"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return notes_dir


def test_list_default_shows_pending_todos_only(lists_workspace):
    res = runner.invoke(app, ["list"])
    assert res.exit_code == 0, res.output
    assert "Buy milk" in res.output
    assert "Write docs" in res.output
    assert "Ship v1" not in res.output
    assert "ignore fenced task" not in res.output
    assert "Hidden task" not in res.output


def test_list_todo_and_all_flag(lists_workspace):
    pending = runner.invoke(app, ["list", "todo"])
    assert pending.exit_code == 0, pending.output
    assert "Buy milk" in pending.output
    assert "Ship v1" not in pending.output

    all_todos = runner.invoke(app, ["list", "todo", "--all"])
    assert all_todos.exit_code == 0, all_todos.output
    assert "Buy milk" in all_todos.output
    assert "Ship v1" in all_todos.output


def test_list_notes_and_flag_equivalent(lists_workspace):
    subcmd = runner.invoke(app, ["list", "note"])
    assert subcmd.exit_code == 0, subcmd.output
    assert "inbox" in subcmd.output
    assert "projects/roadmap" in subcmd.output

    flag = runner.invoke(app, ["list", "--notes"])
    assert flag.exit_code == 0, flag.output
    assert "inbox" in flag.output
    assert "projects/roadmap" in flag.output


def test_list_rejects_conflicting_todo_and_notes_flags(lists_workspace):
    res = runner.invoke(app, ["list", "--todo", "--notes"])
    assert res.exit_code != 0
    assert "Use either --todo or --notes, not both." in res.output


def test_list_empty_workspace(tmp_path: Path, monkeypatch):
    config_dir = tmp_path / "config"
    notes_dir = tmp_path / "empty_notes"
    journal_dir = notes_dir / "journal"
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))
    notes_dir.mkdir(parents=True, exist_ok=True)

    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.toml").write_text(
        "\n".join(
            [
                f'notes_dir = "{notes_dir}"',
                f'journal_dir = "{journal_dir}"',
                f'daily_notes = "{journal_dir / "daily"}"',
                f'weekly_notes = "{journal_dir / "weekly"}"',
                f'monthly_notes = "{journal_dir / "monthly"}"',
                f'yearly_notes = "{journal_dir / "yearly"}"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    todos_res = runner.invoke(app, ["list", "todo"])
    assert todos_res.exit_code == 0, todos_res.output
    assert "No todos found." in todos_res.output

    notes_res = runner.invoke(app, ["list", "note"])
    assert notes_res.exit_code == 0, notes_res.output
    assert "No notes found." in notes_res.output
