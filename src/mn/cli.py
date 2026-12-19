import subprocess
from datetime import date
from typing import Annotated

import typer

from mn import __version__
from mn.config import (
    AppConfig,
    get_editor_cmd,
    get_or_init_config,
    run_first_time_setup,
)
from mn.frontmatter import NoteFrontmatter

app = typer.Typer(
    help="mn - Personal Markdown note-taking CLI",
    no_args_is_help=True,
)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"mn v{__version__}")
        raise typer.Exit()


def parse_custom_meta(meta_items: list[str] | None) -> dict[str, str]:
    """Parses repeatable 'key=value' CLI options into a dictionary."""
    parsed: dict[str, str] = {}
    if not meta_items:
        return parsed
    for item in meta_items:
        if "=" not in item:
            raise typer.BadParameter(
                f"Metadata '{item}' must be in 'key=value' format."
            )
        key, val = item.split("=", 1)
        parsed[key.strip()] = val.strip()
    return parsed


@app.callback()
def startup(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-v",
            callback=version_callback,
            is_eager=True,
            help="Show version and exit.",
        ),
    ] = False,
) -> None:
    """Runs before every subcommand to ensure workspace setup is valid."""
    if ctx.invoked_subcommand == "init":
        return
    ctx.obj = get_or_init_config()


@app.command()
def init() -> None:
    """Run or reset the workspace setup wizard."""
    run_first_time_setup()


@app.command()
def new(
    ctx: typer.Context,
    title: str,
    tag: Annotated[
        list[str] | None,
        typer.Option("--tag", "-t", help="Add tags (repeatable, e.g. -t linux -t cli)"),
    ] = None,
    link: Annotated[
        list[str] | None,
        typer.Option(
            "--link", "-l", help="Add reference URLs or [[wiki-links]] (repeatable)"
        ),
    ] = None,
    alias: Annotated[
        list[str] | None,
        typer.Option(
            "--alias",
            help="Add an alias for this file for better remembering and searching in this file",
        ),
    ] = None,
    meta: Annotated[
        list[str] | None,
        typer.Option("--meta", "-m", help="Custom metadata as key=value (repeatable)"),
    ] = None,
    status: Annotated[
        str,
        typer.Option("--status", "-s", help="Initial note status"),
    ] = "draft",
) -> None:
    """Create and open a new Markdown note in your editor."""
    config: AppConfig = ctx.obj
    slug = title.lower().strip().replace(" ", "-")
    note_file = config.notes_dir / f"{slug}.md"

    if not note_file.exists():
        extra_fields = parse_custom_meta(meta)
        frontmatter = NoteFrontmatter(
            title=title,
            tags=tag or [],
            links=link or [],
            status=status,
            alias=alias or [],
            **extra_fields,
        )
        note_file.write_text(frontmatter.render_note(), encoding="utf-8")

    subprocess.run([*get_editor_cmd(), str(note_file)], check=False)


@app.command()
def today(
    ctx: typer.Context,
    link: Annotated[
        list[str] | None,
        typer.Option(
            "--link", "-l", help="Add reference URLs or [[wiki-links]] (repeatable)"
        ),
    ] = None,
    alias: Annotated[
        list[str] | None,
        typer.Option(
            "--alias",
            help="Add an alias for this file for better remembering and searching in this file",
        ),
    ] = None,
    meta: Annotated[
        list[str] | None,
        typer.Option("--meta", "-m", help="Custom metadata as key=value (repeatable)"),
    ] = None,
) -> None:
    """Create or open today's daily note (YYYY-MM-DD.md) in your editor."""
    config: AppConfig = ctx.obj
    today = date.today()
    title = today.isoformat()
    note_file = config.notes_dir / f"{title}.md"

    if alias is None:
        alias = []
    alias.append(today.strftime("%d %b, %Y"))

    if not note_file.exists():
        extra_fields = parse_custom_meta(meta)
        frontmatter = NoteFrontmatter(
            title=f"{title}",
            tags=["daily"],
            links=link or [],
            alias=alias,
            **extra_fields,
        )
        note_file.write_text(frontmatter.render_note(), encoding="utf-8")

    subprocess.run([*get_editor_cmd(), str(note_file)], check=False)


@app.command(name="list")
def list_notes(ctx: typer.Context) -> None:
    """List all Markdown notes in your workspace."""
    config: AppConfig = ctx.obj
    files = sorted(config.notes_dir.glob("*.md"))
    if not files:
        typer.echo("No notes found.")
        return
    for f in files:
        typer.echo(f"• {f.stem}")
