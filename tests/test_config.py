import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mn import config as config_mod
from mn.config import (
    AppConfig,
    ensure_workspace_ready,
    get_config_dir,
    get_config_file,
    get_editor_cmd,
    get_or_init_config,
    run_first_time_setup,
    save_config,
)

runner = CliRunner()


def _make_config(tmp_path: Path) -> AppConfig:
    notes_dir = tmp_path / "Notes"
    journal_dir = notes_dir / "journal"
    return AppConfig(
        notes_dir=notes_dir,
        journal_dir=journal_dir,
        daily_notes=journal_dir / "daily",
        weekly_notes=journal_dir / "weekly",
        monthly_notes=journal_dir / "monthly",
        yearly_notes=journal_dir / "yearly",
    )


def test_config_paths_respect_env_and_platform_default(tmp_path: Path, monkeypatch):
    override = tmp_path / "custom_mn_config"
    monkeypatch.setenv("MN_CONFIG_DIR", str(override))

    assert get_config_dir() == override
    assert get_config_file() == override / "config.toml"

    monkeypatch.delenv("MN_CONFIG_DIR", raising=False)
    monkeypatch.setattr(
        config_mod,
        "user_config_dir",
        lambda app_name: str(tmp_path / "platform" / app_name),
    )

    assert get_config_dir() == tmp_path / "platform" / "mn"
    assert get_config_file() == tmp_path / "platform" / "mn" / "config.toml"


@pytest.mark.parametrize(
    ("visual", "editor", "expected"),
    [
        ("code --wait", "vim", ["code", "--wait"]),
        (None, "hx -v", ["hx", "-v"]),
        ("", "nano", ["nano"]),
        (None, None, ["nvim"]),
    ],
)
def test_get_editor_cmd_precedence(monkeypatch, visual, editor, expected):
    if visual is None:
        monkeypatch.delenv("VISUAL", raising=False)
    else:
        monkeypatch.setenv("VISUAL", visual)

    if editor is None:
        monkeypatch.delenv("EDITOR", raising=False)
    else:
        monkeypatch.setenv("EDITOR", editor)

    assert get_editor_cmd() == expected


def test_save_and_load_config_round_trip(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("MN_CONFIG_DIR", str(tmp_path / "cfg"))
    cfg = _make_config(tmp_path)

    save_config(cfg)

    config_file = get_config_file()
    assert config_file.exists()

    with open(config_file, "rb") as f:
        raw = tomllib.load(f)
    assert raw["notes_dir"] == str(cfg.notes_dir)
    assert raw["journal_dir"] == str(cfg.journal_dir)
    assert raw["daily_notes"] == str(cfg.daily_notes)
    assert raw["weekly_notes"] == str(cfg.weekly_notes)
    assert raw["monthly_notes"] == str(cfg.monthly_notes)
    assert raw["yearly_notes"] == str(cfg.yearly_notes)

    loaded = get_or_init_config()
    assert loaded == cfg
    assert (cfg.notes_dir / ".templates").is_dir()


def test_ensure_workspace_ready_idempotent(tmp_path: Path):
    cfg = _make_config(tmp_path)
    ensure_workspace_ready(cfg)
    ensure_workspace_ready(cfg)

    assert cfg.notes_dir.is_dir()
    assert (cfg.notes_dir / ".templates").is_dir()


def test_get_or_init_config_runs_setup_when_missing(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("MN_CONFIG_DIR", str(tmp_path / "missing_cfg"))
    expected = _make_config(tmp_path)
    calls = 0

    def fake_setup() -> AppConfig:
        nonlocal calls
        calls += 1
        return expected

    monkeypatch.setattr(config_mod, "run_first_time_setup", fake_setup)

    loaded = get_or_init_config()
    assert calls == 1
    assert loaded == expected


def test_run_first_time_setup_custom_and_defaults(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("MN_CONFIG_DIR", str(tmp_path / "cfg"))
    custom_notes = tmp_path / "my_vault"

    # Typer's CliRunner provides stdin for typer.prompt()
    import typer
    from typer.testing import CliRunner

    app = typer.Typer()

    @app.command()
    def setup() -> None:
        run_first_time_setup()

    res = CliRunner().invoke(app, [], input=f"{custom_notes}\njournal\n")
    assert res.exit_code == 0, res.output

    with open(get_config_file(), "rb") as f:
        saved = tomllib.load(f)
    assert saved["notes_dir"] == str(custom_notes.resolve())
    assert saved["journal_dir"] == str(custom_notes.resolve() / "journal")
    assert (custom_notes / ".templates").is_dir()
