import re
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

import mn
from mn.config import (
    AppConfig,
    get_config_file,
    get_or_init_config,
    run_first_time_setup,
)
from mn.frontmatter import NoteFrontmatter
from mn.journal import (
    create_or_open_monthly_note,
    create_or_open_todays_note,
    create_or_open_weekly_note,
    create_or_open_yearly_note,
    open_or_print,
)
from mn.lists import list_app
from mn.templates import (
    TemplatePathResolver,
    create_user_template,
    parse_template_arg,
    render_note_from_template,
)
from mn.typer_options import (
    AliasOption,
    LinkOption,
    MetaOption,
    NoOpenOption,
    StatusOption,
    TagOption,
    TemplateOption,
    parse_custom_meta,
)

app = typer.Typer(
    name="mn",
    help="Personal Markdown note-taking CLI",
    no_args_is_help=True,
)


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "untitled"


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


@app.command("new")
def new_note(
    ctx: typer.Context,
    title: Annotated[str, typer.Argument(help="Note title.")],
    tags: TagOption = None,
    links: LinkOption = None,
    aliases: AliasOption = None,
    meta: MetaOption = None,
    status: StatusOption = "active",
    template: TemplateOption = None,
    no_open: NoOpenOption = False,
) -> None:
    """Create a new Markdown note with YAML frontmatter."""
    config: AppConfig = ctx.obj
    extra_fields = parse_custom_meta(meta)

    note_file = config.notes_dir / f"{_slugify(title)}.md"
    if not note_file.exists():
        frontmatter = NoteFrontmatter(
            title=title,
            tags=tags or [],
            links=links or [],
            status=status,
            alias=aliases or [],
            **extra_fields,
        )

        if template:
            resolver = TemplatePathResolver.from_config(config)
            override_path, template_name = parse_template_arg(template)
            try:
                template_text = resolver.load_text(
                    "note",
                    override_path=override_path,
                    template_name=template_name,
                )
            except FileNotFoundError as exc:
                typer.echo(f"Error: {exc}", err=True)
                raise typer.Exit(code=1) from exc

            content = render_note_from_template(
                template_text,
                frontmatter,
                now=datetime.now(),
                note_rel_path=Path(note_file.name),
            )
        else:
            content = frontmatter.render_note()

        note_file.write_text(content, encoding="utf-8")

    open_or_print(note_file, no_open)


@app.command("config")
def open_config(no_open: NoOpenOption = False) -> None:
    """Open the mn config.toml file in your editor, or print its path."""
    open_or_print(get_config_file(), no_open)


def new_template(
    ctx: typer.Context,
    name: Annotated[str, typer.Argument(help="Template name, e.g. 'project'.")],
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Overwrite if exists.")
    ] = False,
) -> None:
    """Create a personal note template."""
    config: AppConfig = ctx.obj
    resolver = TemplatePathResolver.from_config(config)
    try:
        target = create_user_template(resolver.user_templates, name, overwrite=force)
    except FileExistsError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Created template: {target}")


@app.command("theme")
def get_this_year_theme():
    typer.echo("2027 Year Theme: Not Lying To Self")


app.command("today")(create_or_open_todays_note)
app.command("week")(create_or_open_weekly_note)
app.command("month")(create_or_open_monthly_note)
app.command("year")(create_or_open_yearly_note)


app.add_typer(list_app, name="list")
