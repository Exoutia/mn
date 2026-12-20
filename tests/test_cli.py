import importlib
import subprocess
from datetime import date
from importlib.metadata import PackageNotFoundError

import pytest
import yaml
from typer.testing import CliRunner

import mn
from mn.cli import app, parse_custom_meta

runner = CliRunner()


def test_version_fallback_when_package_not_found(monkeypatch):
    def _raise(_name: str) -> str:
        raise PackageNotFoundError

    monkeypatch.setattr("importlib.metadata.version", _raise)
    reloaded = importlib.reload(mn)
    assert reloaded.__version__ == "0.0.0-dev"

    # Restore normal module state for any later tests
    monkeypatch.undo()
    importlib.reload(mn)


@pytest.fixture
def isolated_workspace(tmp_path, monkeypatch):
    """Sets up a pre-configured workspace and mocks subprocess.run so nvim never opens."""
    config_dir = tmp_path / "config"
    notes_dir = tmp_path / "notes"
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))

    # Initialize workspace
    runner.invoke(app, ["init"], input=f"{notes_dir}\n")

    # Mock editor launch and record calls
    opened_files: list[str] = []

    def fake_run(cmd, check=False):
        opened_files.append(cmd[-1])
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    return notes_dir, opened_files


def test_no_args_shows_help_and_version():
    help_res = runner.invoke(app, [])
    assert help_res.exit_code == 2
    assert "Personal Markdown note-taking CLI" in help_res.output

    ver_res = runner.invoke(app, ["--version"])
    assert ver_res.exit_code == 0
    assert "mn v" in ver_res.output


def test_new_note_with_metadata_and_list(isolated_workspace):
    notes_dir, opened_files = isolated_workspace

    res = runner.invoke(
        app,
        [
            "new",
            "Arch Setup",
            "-t",
            "linux",
            "-t",
            "arch",
            "-l",
            "https://archlinux.org",
            "-m",
            "os=arch",
            "-s",
            "active",
        ],
    )
    assert res.exit_code == 0

    expected_file = notes_dir / "arch-setup.md"
    assert expected_file.exists()
    assert opened_files == [str(expected_file)]

    content = expected_file.read_text(encoding="utf-8")
    meta = yaml.safe_load(content.split("---")[1])
    assert meta["title"] == "Arch Setup"
    assert meta["tags"] == ["linux", "arch"]
    assert meta["links"] == ["https://archlinux.org"]
    assert meta["os"] == "arch"
    assert meta["status"] == "active"

    # Verify `mn list note` displays the created note
    list_res = runner.invoke(app, ["list", "note"])
    assert list_res.exit_code == 0
    assert "• arch-setup" in list_res.output


def test_new_note_rejects_invalid_meta_format(isolated_workspace):
    res = runner.invoke(app, ["new", "Bad Meta", "-m", "missing_equals_sign"])
    assert res.exit_code != 0
    assert "must be in 'key=value' format" in res.output


def test_parse_custom_meta_with_no_data(isolated_workspace):
    assert parse_custom_meta(meta_items=None) == {}


def test_today_note_creation(isolated_workspace):
    notes_dir, opened_files = isolated_workspace
    today_str = date.today().isoformat()

    res = runner.invoke(app, ["today", "-m", "mood=focused"])
    assert res.exit_code == 0

    expected_file = notes_dir / f"{today_str}.md"
    assert expected_file.exists()
    assert opened_files == [str(expected_file)]

    meta = yaml.safe_load(expected_file.read_text(encoding="utf-8").split("---")[1])
    assert meta["tags"] == ["daily"]
    assert meta["mood"] == "focused"


def test_list_todos_pending_all_and_empty(isolated_workspace):
    notes_dir, _ = isolated_workspace

    # Empty workspace
    empty_res = runner.invoke(app, ["list", "todo"])
    assert empty_res.exit_code == 0
    assert "No todos found." in empty_res.output

    # Add pending + completed tasks
    (notes_dir / "tasks.md").write_text(
        "- [ ] pending task\n- [x] finished task\n",
        encoding="utf-8",
    )

    pending_res = runner.invoke(app, ["list", "todo"])
    assert pending_res.exit_code == 0
    assert "pending task" in pending_res.output
    assert "finished task" not in pending_res.output

    all_res = runner.invoke(app, ["list", "todo", "--all"])
    assert all_res.exit_code == 0
    assert "pending task" in all_res.output
    assert "finished task" in all_res.output


def test_list_notes_empty_workspace(tmp_path, monkeypatch):
    config_dir = tmp_path / "cfg"
    notes_dir = tmp_path / "empty_notes"
    notes_dir.mkdir()
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))
    runner.invoke(app, ["init"], input=f"{notes_dir}\n")

    res = runner.invoke(app, ["list", "note"])
    assert res.exit_code == 0
    assert "No notes found." in res.output


def test_list_default_and_todo_subcommand(isolated_workspace):
    default_res = runner.invoke(app, ["list"])
    assert default_res.exit_code == 0
    assert "No todos found." in default_res.output

    todo_res = runner.invoke(app, ["list", "todo"])
    assert todo_res.exit_code == 0
    assert "No todos found." in todo_res.output


def test_list_notes_subcommand_and_flag(isolated_workspace):
    notes_dir, _ = isolated_workspace
    (notes_dir / "alpha.md").write_text("---\ntitle: Alpha\n---\n", encoding="utf-8")
    nested = notes_dir / "study"
    nested.mkdir()
    (nested / "graphs.md").write_text("---\ntitle: Graphs\n---\n", encoding="utf-8")

    note_sub = runner.invoke(app, ["list", "note"])
    assert note_sub.exit_code == 0
    assert "• alpha" in note_sub.output
    assert "• study/graphs" in note_sub.output

    notes_flag = runner.invoke(app, ["list", "--notes"])
    assert notes_flag.exit_code == 0
    assert "• alpha" in notes_flag.output
    assert "• study/graphs" in notes_flag.output


def test_list_rejects_conflicting_flags(isolated_workspace):
    res = runner.invoke(app, ["list", "--todo", "--notes"])
    assert res.exit_code != 0
    assert "Use either --todo or --notes, not both." in res.output


def test_new_and_today_no_open_skips_editor(isolated_workspace, monkeypatch):
    notes_dir, opened_files = isolated_workspace
    monkeypatch.setenv("VISUAL", "code --wait")

    new_res = runner.invoke(app, ["new", "No Open Note", "--no-open"])
    assert new_res.exit_code == 0
    assert str(notes_dir / "no-open-note.md") in new_res.output

    today_res = runner.invoke(app, ["today", "--no-open"])
    assert today_res.exit_code == 0
    assert str(notes_dir / f"{date.today().isoformat()}.md") in today_res.output

    assert opened_files == []


def test_multi_word_editor_passes_file_as_last_arg(isolated_workspace, monkeypatch):
    notes_dir, _ = isolated_workspace
    seen_cmds: list[list[str]] = []

    def capture_run(cmd, check=False):
        seen_cmds.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", capture_run)
    monkeypatch.setenv("VISUAL", "code --wait")

    res = runner.invoke(app, ["new", "Editor Test"])
    assert res.exit_code == 0
    assert seen_cmds == [["code", "--wait", str(notes_dir / "editor-test.md")]]
