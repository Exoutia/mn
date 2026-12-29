import importlib
import importlib.metadata as mn_metadata
import subprocess
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

import mn
from mn.cli import app
from mn.file_utils import _slugify

runner = CliRunner()


def _parse_frontmatter(path: Path) -> tuple[dict, str]:
    parts = path.read_text(encoding="utf-8").split("---")
    return yaml.safe_load(parts[1]), parts[2]


@pytest.fixture
def cli_workspace(tmp_path: Path, monkeypatch):
    """Isolated mn workspace with mocked editor execution."""
    config_dir = tmp_path / "config"
    notes_dir = tmp_path / "notes"
    journal_dir_name = "journal"
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))

    opened: list[list[str]] = []

    def fake_run(cmd, check=False):
        opened.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)

    init_res = runner.invoke(
        app,
        ["init"],
        input=f"{notes_dir}\n{journal_dir_name}\n",
    )
    assert init_res.exit_code == 0, init_res.output

    return notes_dir, config_dir, opened


def test_init_version_fallback_when_package_not_found(monkeypatch):
    def raise_not_found(_dist_name: str) -> str:
        raise PackageNotFoundError

    monkeypatch.setattr(mn_metadata, "version", raise_not_found)
    reloaded = importlib.reload(mn)
    try:
        assert reloaded.__version__ == "0.0.0-dev"
    finally:
        monkeypatch.undo()
        importlib.reload(mn)


def test_cli_version_and_no_args_help():
    version_res = runner.invoke(app, ["--version"])
    assert version_res.exit_code == 0
    assert f"mn v{mn.__version__}" in version_res.output

    short_res = runner.invoke(app, ["-v"])
    assert short_res.exit_code == 0
    assert f"mn v{mn.__version__}" in short_res.output

    help_res = runner.invoke(app, [])
    assert help_res.exit_code in (0, 2)
    assert "Personal Markdown note-taking CLI" in help_res.output


@pytest.mark.parametrize(
    ("raw_title", "expected"),
    [
        ("Hello World!", "hello-world"),
        ("  My   Note -- 2026  ", "my-note-2026"),
        ("!!!", "untitled"),
    ],
)
def test_slugify(raw_title: str, expected: str):
    assert _slugify(raw_title) == expected


def test_init_creates_config_and_workspace(tmp_path: Path, monkeypatch):
    config_dir = tmp_path / "config"
    notes_dir = tmp_path / "notes"
    monkeypatch.setenv("MN_CONFIG_DIR", str(config_dir))

    res = runner.invoke(app, ["init"], input=f"{notes_dir}\njournal\n")
    assert res.exit_code == 0, res.output
    assert (config_dir / "config.toml").exists()
    assert notes_dir.exists()
    assert (notes_dir / ".templates").exists()


def test_new_note_with_personal_template_name_and_file(
    cli_workspace, tmp_path: Path
) -> None:
    notes_dir, _, _ = cli_workspace
    tpl_dir = notes_dir / ".templates"
    tpl_dir.mkdir(parents=True, exist_ok=True)
    (tpl_dir / "project.md").write_text(
        "---\ntags:\n  - roadmap\n---\n## Scope\n", encoding="utf-8"
    )

    res = runner.invoke(
        app,
        ["create", "note", "Project Beta", "--template", "project", "--no-open"],
    )
    assert res.exit_code == 0, res.output
    beta = (notes_dir / "project-beta.md").read_text(encoding="utf-8")
    assert "roadmap" in beta
    assert "## Scope" in beta

    custom_file = tmp_path / "spec.md"
    custom_file.write_text("## Requirements\n", encoding="utf-8")
    res2 = runner.invoke(
        app,
        ["create", "note", "Spec Doc", "--template", str(custom_file), "--no-open"],
    )
    assert res2.exit_code == 0, res2.output
    assert "## Requirements" in (notes_dir / "spec-doc.md").read_text(encoding="utf-8")


def test_new_note_creates_frontmatter_and_opens_editor(cli_workspace):
    notes_dir, _, opened = cli_workspace
    expected = notes_dir / "project-alpha-notes.md"

    res = runner.invoke(
        app,
        [
            "create",
            "note",
            "Project Alpha Notes!",
            "--tag",
            "work",
            "--tag",
            "planning",
            "-l",
            "[[Roadmap]]",
            "--alias",
            "alpha",
            "-m",
            "priority=high",
            "-s",
            "draft",
        ],
    )
    assert res.exit_code == 0, res.output
    assert expected.exists()
    assert len(opened) == 1
    assert opened[0][-1] == str(expected)

    meta, body = _parse_frontmatter(expected)
    assert meta["title"] == "Project Alpha Notes!"
    assert meta["tags"] == ["work", "planning"]
    assert meta["links"] == ["[[Roadmap]]"]
    assert meta["alias"] == ["alpha"]
    assert meta["priority"] == "high"
    assert meta["status"] == "draft"
    assert "# Project Alpha Notes!" in body


def test_new_note_no_open_and_preserves_existing_file(cli_workspace):
    notes_dir, _, opened = cli_workspace
    expected = notes_dir / "existing-note.md"

    first = runner.invoke(app, ["create", "note", "Existing Note", "--no-open"])
    assert first.exit_code == 0, first.output
    assert str(expected) in first.output
    assert opened == []

    expected.write_text(
        expected.read_text(encoding="utf-8") + "\nKeep this line.\n",
        encoding="utf-8",
    )

    second = runner.invoke(
        app,
        ["create", "note", "Existing Note", "-m", "changed=true", "--no-open"],
    )
    assert second.exit_code == 0, second.output
    meta, body = _parse_frontmatter(expected)
    assert "changed" not in meta
    assert "Keep this line." in body


def test_new_note_rejects_invalid_meta(cli_workspace):
    _, _, opened = cli_workspace

    res = runner.invoke(
        app,
        ["create", "Bad Meta", "-m", "not-a-pair", "--no-open"],
    )
    assert res.exit_code != 0
    assert opened == []


def test_cli_wires_list_and_journal_commands(cli_workspace):
    _, _, opened = cli_workspace

    assert runner.invoke(app, ["list"]).exit_code == 0
    assert runner.invoke(app, ["list", "note"]).exit_code == 0
    assert runner.invoke(app, ["today", "--no-open"]).exit_code == 0
    assert runner.invoke(app, ["week", "--no-open"]).exit_code == 0
    assert runner.invoke(app, ["month", "--no-open"]).exit_code == 0
    assert runner.invoke(app, ["year", "--no-open"]).exit_code == 0
    assert opened == []
