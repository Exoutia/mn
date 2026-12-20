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
from mn.todos import extract_todos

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


def _open_or_print(note_file, no_open: bool) -> None:
    if no_open:
        typer.echo(str(note_file))
        return
    subprocess.run([*get_editor_cmd(), str(note_file)], check=False)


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
    no_open: Annotated[
        bool,
        typer.Option("--no-open", help="Create the note without opening your editor."),
    ] = False,
) -> None:
    """Create and open a new Markdown note in your editor."""
    config: AppConfig = ctx.obj
    slug = "-".join(title.lower().strip().split())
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

    _open_or_print(note_file, no_open)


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
    no_open: Annotated[
        bool,
        typer.Option("--no-open", help="Create the note without opening your editor."),
    ] = False,
) -> None:
    """Create or open today's daily note (YYYY-MM-DD.md) in your editor."""
    config: AppConfig = ctx.obj
    current_date = date.today()
    title = current_date.isoformat()
    note_file = config.notes_dir / f"{title}.md"

    aliases = list(alias or [])
    aliases.append(current_date.strftime("%d %b, %Y"))

    if not note_file.exists():
        extra_fields = parse_custom_meta(meta)
        frontmatter = NoteFrontmatter(
            title=title,
            tags=["daily"],
            links=link or [],
            status="active",
            alias=aliases,
            **extra_fields,
        )
        note_file.write_text(frontmatter.render_note(), encoding="utf-8")

    _open_or_print(note_file, no_open)


list_app = typer.Typer(
    help="List items; by default shows pending todos.",
    no_args_is_help=False,
)


@list_app.callback(invoke_without_command=True)
def list_default(
    ctx: typer.Context,
    todo: Annotated[bool, typer.Option("--todo", "-t", help="Show all todos.")] = False,
    notes: Annotated[
        bool, typer.Option("--notes", "-n", help="Show all markdown notes.")
    ] = False,
) -> None:
    """List items using flags or default to todos when no subcommand is given."""
    if ctx.invoked_subcommand is not None:
        return

    if todo and notes:
        raise typer.BadParameter("Use either --todo or --notes, not both.")

    if notes:
        list_notes(ctx)
    else:
        list_todos(ctx)


@list_app.command("todo")
def list_todos(
    ctx: typer.Context,
    all_items: Annotated[
        bool,
        typer.Option("--all", "-a", help="Include completed todos."),
    ] = False,
) -> None:
    """Show todos across your notes workspace."""
    config: AppConfig = ctx.obj
    todos = extract_todos(config.notes_dir, include_done=all_items)
    if not todos:
        typer.echo("No todos found.")
        return

    for item in todos:
        marker = "x" if item.done else " "
        typer.echo(f"[{marker}] {item.path}:{item.line_no} — {item.text}")


@list_app.command(name="note")
def list_notes(ctx: typer.Context) -> None:
    """List all Markdown notes in your workspace."""
    config: AppConfig = ctx.obj
    files = sorted(config.notes_dir.rglob("*.md"))
    if not files:
        typer.echo("No notes found.")
        return
    for f in files:
        rel = f.relative_to(config.notes_dir).with_suffix("")
        typer.echo(f"• {rel}")


app.add_typer(list_app, name="list")
