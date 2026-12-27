import subprocess
from datetime import date, datetime
from pathlib import Path

import typer

from mn.config import AppConfig, get_editor_cmd
from mn.frontmatter import NoteFrontmatter
from mn.templates import TemplatePathResolver, render_note_from_template
from mn.typer_options import (
    AliasOption,
    LinkOption,
    MetaOption,
    NoOpenOption,
    TagOption,
    parse_custom_meta,
)


def open_or_print(file_path: Path, no_open: bool) -> None:
    """Open a note in the configured editor, or print its path when --no-open is set."""
    if no_open:
        typer.echo(str(file_path))
        return

    cmd = [*get_editor_cmd(), str(file_path)]
    subprocess.run(cmd, check=False)


def _merge_unique(base: list[str], extra: list[str] | None) -> list[str]:
    merged = list(base)
    for item in extra or []:
        if item and item not in merged:
            merged.append(item)
    return merged


def _write_period_note(
    config: AppConfig,
    *,
    period: str,
    base_dir: Path,
    title: str,
    default_tag: str,
    default_aliases: list[str],
    tag: list[str] | None = None,
    link: list[str] | None = None,
    alias: list[str] | None = None,
    meta: list[str] | None = None,
    no_open: bool = False,
    template_path: Path | None = None,
    template_name: str | None = None,
) -> Path:
    base_dir.mkdir(parents=True, exist_ok=True)
    note_file = base_dir / f"{title}.md"

    merged_tags = _merge_unique([default_tag], tag)
    merged_aliases = _merge_unique(default_aliases, alias)

    if not note_file.exists():
        now = datetime.now().astimezone()
        ts = now.isoformat(timespec="seconds")
        extra_fields = parse_custom_meta(meta)
        frontmatter = NoteFrontmatter(
            title=title,
            created=ts,
            updated=ts,
            tags=merged_tags,
            links=link or [],
            status="active",
            alias=merged_aliases,
            **extra_fields,
        )

        resolver = TemplatePathResolver.from_config(config)
        template_text = resolver.load_text(
            period,
            override_path=template_path,
            template_name=template_name,
        )
        note_rel_path = (
            note_file.relative_to(config.notes_dir)
            if note_file.is_relative_to(config.notes_dir)
            else note_file
        )
        rendered = render_note_from_template(
            template_text,
            frontmatter,
            now=now,
            note_rel_path=note_rel_path,
        )
        note_file.write_text(rendered, encoding="utf-8")

    open_or_print(note_file, no_open)
    return note_file


def write_todays_note(
    config: AppConfig,
    *,
    tag: list[str] | None = None,
    link: list[str] | None = None,
    alias: list[str] | None = None,
    meta: list[str] | None = None,
    no_open: bool = False,
    template_path: Path | None = None,
    template_name: str | None = None,
) -> Path:
    now = datetime.now().astimezone()
    today_date = now.date()
    today_dir = config.daily_notes / str(today_date.year) / str(today_date.month)
    return _write_period_note(
        config,
        period="daily",
        base_dir=today_dir,
        title=today_date.isoformat(),
        default_tag="daily",
        default_aliases=[today_date.strftime("%d %b, %Y")],
        tag=tag,
        link=link,
        alias=alias,
        meta=meta,
        no_open=no_open,
        template_path=template_path,
        template_name=template_name,
    )


def write_weekly_note(
    config: AppConfig,
    *,
    tag: list[str] | None = None,
    link: list[str] | None = None,
    alias: list[str] | None = None,
    meta: list[str] | None = None,
    no_open: bool = False,
    template_path: Path | None = None,
    template_name: str | None = None,
) -> Path:
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    week_dir = config.weekly_notes / str(iso_year)
    return _write_period_note(
        config,
        period="weekly",
        base_dir=week_dir,
        title=f"{iso_year}-W{iso_week:02d}",
        default_tag="weekly",
        default_aliases=[f"Week {iso_week}, {iso_year}"],
        tag=tag,
        link=link,
        alias=alias,
        meta=meta,
        no_open=no_open,
        template_path=template_path,
        template_name=template_name,
    )


def write_monthly_note(
    config: AppConfig,
    *,
    tag: list[str] | None = None,
    link: list[str] | None = None,
    alias: list[str] | None = None,
    meta: list[str] | None = None,
    no_open: bool = False,
    template_path: Path | None = None,
    template_name: str | None = None,
) -> Path:
    today = date.today()
    month_dir = config.monthly_notes / str(today.year)
    return _write_period_note(
        config,
        period="monthly",
        base_dir=month_dir,
        title=f"{today.year}-{today.month:02d}",
        default_tag="monthly",
        default_aliases=[today.strftime("%B %Y")],
        tag=tag,
        link=link,
        alias=alias,
        meta=meta,
        no_open=no_open,
        template_path=template_path,
        template_name=template_name,
    )


def write_yearly_note(
    config: AppConfig,
    *,
    tag: list[str] | None = None,
    link: list[str] | None = None,
    alias: list[str] | None = None,
    meta: list[str] | None = None,
    no_open: bool = False,
    template_path: Path | None = None,
    template_name: str | None = None,
) -> Path:
    today = date.today()
    return _write_period_note(
        config,
        period="yearly",
        base_dir=config.yearly_notes,
        title=str(today.year),
        default_tag="yearly",
        default_aliases=[f"Year {today.year}"],
        tag=tag,
        link=link,
        alias=alias,
        meta=meta,
        no_open=no_open,
        template_path=template_path,
        template_name=template_name,
    )


def create_or_open_todays_note(
    ctx: typer.Context,
    tag: TagOption = None,
    link: LinkOption = None,
    alias: AliasOption = None,
    meta: MetaOption = None,
    no_open: NoOpenOption = False,
) -> Path:
    """Create or open today's daily note (YYYY-MM-DD.md) in your editor."""
    return write_todays_note(
        ctx.obj, tag=tag, link=link, alias=alias, meta=meta, no_open=no_open
    )


def create_or_open_weekly_note(
    ctx: typer.Context,
    tag: TagOption = None,
    link: LinkOption = None,
    alias: AliasOption = None,
    meta: MetaOption = None,
    no_open: NoOpenOption = False,
) -> Path:
    """Create or open this week's journal note (YYYY-Www.md) in your editor."""
    return write_weekly_note(
        ctx.obj, tag=tag, link=link, alias=alias, meta=meta, no_open=no_open
    )


def create_or_open_monthly_note(
    ctx: typer.Context,
    tag: TagOption = None,
    link: LinkOption = None,
    alias: AliasOption = None,
    meta: MetaOption = None,
    no_open: NoOpenOption = False,
) -> Path:
    """Create or open this month's journal note (YYYY-MM.md) in your editor."""
    return write_monthly_note(
        ctx.obj, tag=tag, link=link, alias=alias, meta=meta, no_open=no_open
    )


def create_or_open_yearly_note(
    ctx: typer.Context,
    tag: TagOption = None,
    link: LinkOption = None,
    alias: AliasOption = None,
    meta: MetaOption = None,
    no_open: NoOpenOption = False,
) -> Path:
    """Create or open this year's journal note (YYYY.md) in your editor."""
    return write_yearly_note(
        ctx.obj, tag=tag, link=link, alias=alias, meta=meta, no_open=no_open
    )
