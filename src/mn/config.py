import os
import shlex
import tomllib
from pathlib import Path

import tomli_w
import typer
from platformdirs import user_config_dir
from pydantic import BaseModel


def get_config_dir() -> Path:
    return Path(os.getenv("MN_CONFIG_DIR", user_config_dir("mn")))


def get_config_file() -> Path:
    return get_config_dir() / "config.toml"


class AppConfig(BaseModel):
    notes_dir: Path
    journal_dir: Path
    daily_notes: Path
    weekly_notes: Path
    monthly_notes: Path
    yearly_notes: Path


def get_editor_cmd() -> list[str]:
    """Resolves the user's preferred editor command from environment variables."""
    editor = os.getenv("VISUAL") or os.getenv("EDITOR") or "nvim"
    return shlex.split(editor)


def save_config(config: AppConfig) -> None:
    config_dir = get_config_dir()
    config_file = get_config_file()
    config_dir.mkdir(parents=True, exist_ok=True)

    data = {
        "notes_dir": str(config.notes_dir),
        "journal_dir": str(config.journal_dir),
        "daily_notes": str(config.daily_notes),
        "weekly_notes": str(config.weekly_notes),
        "monthly_notes": str(config.monthly_notes),
        "yearly_notes": str(config.yearly_notes),
    }
    with open(config_file, "wb") as f:
        tomli_w.dump(data, f)


def ensure_workspace_ready(config: AppConfig) -> None:
    """Verifies that the notes folder and subfolders exist on every run."""
    config.notes_dir.mkdir(parents=True, exist_ok=True)
    (config.notes_dir / ".templates").mkdir(exist_ok=True)


def run_first_time_setup() -> AppConfig:
    typer.secho(
        "Welcome to mn! Let's set up your workspace.", fg=typer.colors.CYAN, bold=True
    )

    default_notes = Path.home() / "Notes"
    raw_path = typer.prompt(
        "Where do you want to store your notes?", default=str(default_notes)
    )
    notes_path = Path(raw_path).expanduser().resolve()
    default_jouranl_dir_name = "jounral"
    journal_dir_name = typer.prompt(
        "what folder should be used for journal folder?",
        default=str(default_jouranl_dir_name),
    )

    journal_dir_path = notes_path / journal_dir_name
    daily_notes = journal_dir_path / "daily"
    monthly_notes = journal_dir_path / "monthly"
    weekly_notes = journal_dir_path / "weekly"
    yearly_notes = journal_dir_path / "yearly"
    config = AppConfig(
        notes_dir=notes_path,
        journal_dir=journal_dir_path,
        daily_notes=daily_notes,
        weekly_notes=weekly_notes,
        monthly_notes=monthly_notes,
        yearly_notes=yearly_notes,
    )
    save_config(config)
    ensure_workspace_ready(config)

    typer.secho(
        f"✅ Setup complete! Config saved to {get_config_file()}", fg=typer.colors.GREEN
    )
    return config


def get_or_init_config() -> AppConfig:
    """Loads existing config and verifies workspace, or runs first-time setup."""
    config_file = get_config_file()
    if not config_file.exists():
        return run_first_time_setup()

    with open(config_file, "rb") as f:
        raw_data = tomllib.load(f)

    config = AppConfig(**raw_data)
    ensure_workspace_ready(config)
    return config
