from typing import Annotated

import typer

import mn
from mn.config import (
    get_config_file,
    get_or_init_config,
    run_first_time_setup,
)
from mn.create_app_command import create_app
from mn.file_utils import open_or_print
from mn.journal_command import (
    create_or_open_monthly_note,
    create_or_open_todays_note,
    create_or_open_weekly_note,
    create_or_open_yearly_note,
)
from mn.list_app_command import list_app
from mn.typer_options import (
    NoOpenOption,
)

app = typer.Typer(
    name="mn",
    help="Personal Markdown note-taking CLI",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"mn v{mn.__version__}")
        raise typer.Exit()


@app.callback()
def main(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-v",
            callback=_version_callback,
            is_eager=True,
            help="Show version and exit.",
        ),
    ] = False,
) -> None:
    if ctx.invoked_subcommand in (None, "init"):
        return
    ctx.obj = get_or_init_config()


@app.command("init")
def init_workspace() -> None:
    """Run or re-run first-time workspace setup."""
    run_first_time_setup()


@app.command("config")
def open_config(no_open: NoOpenOption = False) -> None:
    """Open the mn config.toml file in your editor, or print its path."""
    open_or_print(get_config_file(), no_open)


app.command("today")(create_or_open_todays_note)
app.command("week")(create_or_open_weekly_note)
app.command("month")(create_or_open_monthly_note)
app.command("year")(create_or_open_yearly_note)


app.add_typer(list_app, name="list")
app.add_typer(create_app, name="create")
