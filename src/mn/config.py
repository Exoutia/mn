import os
import shlex
import tomllib
from pathlib import Path

import tomli_w
import typer
from platformdirs import user_config_dir
from pydantic import BaseModel, Field

from mn.templates import seed_periodic_templates

DEFAULT_DAILY_TEMPLATE_NAME = "default-daily-note-template.md"
DEFAULT_WEEKLY_TEMPLATE_NAME = "default-weekly-note-template.md"
DEFAULT_MONTHLY_TEMPLATE_NAME = "default-monthly-note-template.md"
DEFAULT_YEARLY_TEMPLATE_NAME = "default-yearly-note-template.md"


def get_config_dir() -> Path:
    return Path(os.getenv("MN_CONFIG_DIR", user_config_dir("mn")))


def get_config_template_dir() -> Path:
    return get_config_dir() / "templates"


def get_config_file() -> Path:
    return get_config_dir() / "config.toml"


class AppConfig(BaseModel):
    notes_dir: Path
    journal_dir: Path
    daily_notes: Path
    weekly_notes: Path
    monthly_notes: Path
    yearly_notes: Path
    default_templates: Path = Field(default_factory=get_config_template_dir)
    user_templates: Path | None = None
    daily_note_template_name: str = DEFAULT_DAILY_TEMPLATE_NAME
    weekly_note_template_name: str = DEFAULT_WEEKLY_TEMPLATE_NAME
    monthly_note_template_name: str = DEFAULT_MONTHLY_TEMPLATE_NAME
    yearly_note_template_name: str = DEFAULT_YEARLY_TEMPLATE_NAME

    def model_post_init(self, __context: object, /) -> None:
        if self.user_templates is None:
            self.user_templates = self.notes_dir / ".templates"


def get_editor_cmd() -> list[str]:
    """Resolves the user's preferred editor command from environment variables."""
    editor = os.getenv("VISUAL") or os.getenv("EDITOR") or "nvim"
    return shlex.split(editor)


def save_config(config: AppConfig) -> None:
    config_dir = get_config_dir()
    config_file = get_config_file()
    config_dir.mkdir(parents=True, exist_ok=True)
    seed_periodic_templates(config.default_templates)

    user_templates = config.user_templates or (config.notes_dir / ".templates")
    data = {
        "notes_dir": str(config.notes_dir),
        "journal_dir": str(config.journal_dir),
        "daily_notes": str(config.daily_notes),
        "weekly_notes": str(config.weekly_notes),
        "monthly_notes": str(config.monthly_notes),
        "yearly_notes": str(config.yearly_notes),
        "default_templates": str(config.default_templates),
        "user_templates": str(user_templates),
        "daily_note_template_name": config.daily_note_template_name,
        "weekly_note_template_name": config.weekly_note_template_name,
        "monthly_note_template_name": config.monthly_note_template_name,
        "yearly_note_template_name": config.yearly_note_template_name,
    }
    with open(config_file, "wb") as f:
        tomli_w.dump(data, f)


def ensure_workspace_ready(config: AppConfig) -> None:
    """Verifies that the notes folder, templates, and subfolders exist on every run."""
    config.notes_dir.mkdir(parents=True, exist_ok=True)
    user_templates = config.user_templates or (config.notes_dir / ".templates")
    user_templates.mkdir(parents=True, exist_ok=True)
    seed_periodic_templates(config.default_templates)


def run_first_time_setup() -> AppConfig:
    typer.secho(
        "Welcome to mn! Let's set up your workspace.", fg=typer.colors.CYAN, bold=True
    )

    default_notes = Path.home() / "Notes"
    raw_path = typer.prompt(
        "Where do you want to store your notes?", default=str(default_notes)
    )
    notes_path = Path(raw_path).expanduser().resolve()
    default_journal_dir_name = "journal"
    journal_dir_name = typer.prompt(
        "what folder should be used for journal folder?",
        default=str(default_journal_dir_name),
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
        default_templates=get_config_template_dir(),
        user_templates=notes_path / ".templates",
        daily_note_template_name=DEFAULT_DAILY_TEMPLATE_NAME,
        weekly_note_template_name=DEFAULT_WEEKLY_TEMPLATE_NAME,
        monthly_note_template_name=DEFAULT_MONTHLY_TEMPLATE_NAME,
        yearly_note_template_name=DEFAULT_YEARLY_TEMPLATE_NAME,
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
