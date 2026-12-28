from typing import Annotated

import typer

from mn.config import AppConfig
from mn.todos import extract_todos

list_app = typer.Typer(
    help="List items; by default shows pending todos.",
    no_args_is_help=False,
)


@list_app.callback(invoke_without_command=True)
def list_default(
    ctx: typer.Context,
    todo: Annotated[
        bool, typer.Option("--todo", "--tag", help="Show all todos.")
    ] = False,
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
