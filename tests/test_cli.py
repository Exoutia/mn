import subprocess
from datetime import date

import pytest
import yaml
from typer.testing import CliRunner

from mn.cli import app, parse_custom_meta

runner = CliRunner()

import importlib
from importlib.metadata import PackageNotFoundError

import mn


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
        opened_files.append(cmd[1])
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

    # Verify `mn list` displays the created note
    list_res = runner.invoke(app, ["list"])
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
