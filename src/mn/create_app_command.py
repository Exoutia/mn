from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from mn.config import AppConfig
from mn.file_utils import _slugify, open_or_print
from mn.frontmatter import NoteFrontmatter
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

create_app = typer.Typer(
    help="Create items; by default create a new note.",
    no_args_is_help=False,
)


@create_app.callback(invoke_without_command=True)
def create_default(
    ctx: typer.Context,
    notes: Annotated[
        bool,
        typer.Option("--notes", "-n", help="List existing Markdown notes."),
    ] = False,
) -> None:
    """Default handler for `mn new` when no subcommand is given."""
    if ctx.invoked_subcommand is not None:
        return

    config: AppConfig = ctx.obj
    if notes:
        existing = sorted(p.name for p in config.notes_dir.glob("*.md"))
        for name in existing:
            typer.echo(name)
        return

    title = typer.prompt("Note title").strip()
    if not title:
        typer.echo("Error: Note title cannot be empty.", err=True)
        raise typer.Exit(code=1)

    new_note(ctx=ctx, title=title)


@create_app.command("note")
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
        now = datetime.now().astimezone()
        ts = now.isoformat()
        frontmatter = NoteFrontmatter(
            title=title,
            created=ts,
            updated=ts,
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
                now=now,
                note_rel_path=Path(note_file.name),
            )
        else:
            content = frontmatter.render_note(f"# {title}\n\n")

        note_file.parent.mkdir(parents=True, exist_ok=True)
        note_file.write_text(content, encoding="utf-8")

    open_or_print(note_file, no_open)


@create_app.command("template")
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
