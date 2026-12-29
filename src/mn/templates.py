import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from mn.frontmatter import NoteFrontmatter

_TOKEN_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

BUILTIN_PERIODIC_TEMPLATES: dict[str, str] = {
    "default-daily-note-template.md": "## {{time}}\n\n## Notes\n\n",
    "default-weekly-note-template.md": "## Goals\n\n- [ ]\n\n## Review\n\n",
    "default-monthly-note-template.md": "## Highlights\n\n## Notes\n\n",
    "default-yearly-note-template.md": "## Themes\n\n## Notes\n\n",
}


@dataclass(frozen=True)
class RenderContext:
    frontmatter: NoteFrontmatter
    now: datetime
    note_rel_path: Path


TokenHandler = Callable[[RenderContext], str]

TOKEN_REGISTRY: dict[str, TokenHandler] = {
    "title": lambda ctx: ctx.frontmatter.title,
    "status": lambda ctx: ctx.frontmatter.status,
    "created": lambda ctx: ctx.frontmatter.created,
    "updated": lambda ctx: ctx.frontmatter.updated,
    "tags": lambda ctx: ", ".join(ctx.frontmatter.tags),
    "aliases": lambda ctx: ", ".join(ctx.frontmatter.alias or []),
    "links": lambda ctx: ", ".join(ctx.frontmatter.links),
    "date": lambda ctx: ctx.now.strftime("%Y-%m-%d"),
    "time": lambda ctx: ctx.now.strftime("%H:%M"),
    "curr_time": lambda ctx: ctx.now.strftime("%H:%M"),
    "time_12h": lambda ctx: ctx.now.strftime("%I:%M %p"),
    "path": lambda ctx: ctx.note_rel_path.as_posix(),
    "folder": lambda ctx: (
        ""
        if ctx.note_rel_path.parent == Path(".")
        else ctx.note_rel_path.parent.as_posix()
    ),
}


def seed_periodic_templates(templates_dir: Path) -> Path:
    """Create starter periodic templates once without overwriting edits."""
    templates_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in BUILTIN_PERIODIC_TEMPLATES.items():
        target = templates_dir / filename
        if not target.exists():
            target.write_text(content, encoding="utf-8")
    return templates_dir


STARTER_TEMPLATE = """---
tags:
  - {name}
status: active
---

# {{{{title}}}}

Created: {{{{date}}}} {{{{time}}}}

## Overview

## Tasks
- [ ]
"""


def create_user_template(
    templates_dir: Path,
    name: str,
    *,
    content: str | None = None,
    overwrite: bool = False,
) -> Path:
    templates_dir.mkdir(parents=True, exist_ok=True)
    filename = name if name.endswith(".md") else f"{name}.md"
    target = templates_dir / filename
    if target.exists() and not overwrite:
        raise FileExistsError(f"Template already exists: {target}")

    body = content if content is not None else STARTER_TEMPLATE.format(name=name)
    target.write_text(body, encoding="utf-8")
    return target


class TemplatePathResolver(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_templates: Path
    default_templates: Path
    template_names: dict[str, str] = Field(default_factory=dict)

    @classmethod
    def from_config(cls, config) -> TemplatePathResolver:
        user_templates = config.user_templates or (config.notes_dir / ".templates")
        return cls(
            user_templates=user_templates,
            default_templates=config.default_templates,
            template_names={
                "daily": config.daily_note_template_name,
                "weekly": config.weekly_note_template_name,
                "monthly": config.monthly_note_template_name,
                "yearly": config.yearly_note_template_name,
            },
        )

    @staticmethod
    def _candidate_names(name: str) -> list[str]:
        names = [name]
        if not name.endswith(".md"):
            names.append(f"{name}.md")
        return names

    def resolve_path(
        self,
        kind: str,
        *,
        override_path: Path | None = None,
        template_name: str | None = None,
    ) -> Path | None:
        if override_path is not None:
            resolved_override = Path(override_path).expanduser()
            if not resolved_override.is_file():
                raise FileNotFoundError(f"Template not found: {resolved_override}")
            return resolved_override

        explicit_name = template_name is not None
        name = template_name or self.template_names.get(kind)
        if not name:
            return None

        candidates = self._candidate_names(name) if explicit_name else [name]

        for folder in (self.user_templates, self.default_templates):
            for candidate_name in candidates:
                candidate = folder / candidate_name
                if candidate.is_file():
                    return candidate

        if explicit_name:
            searched = ", ".join(
                str(folder / c)
                for folder in (self.user_templates, self.default_templates)
                for c in candidates
            )
            raise FileNotFoundError(
                f"Template '{template_name}' not found. Searched: {searched}"
            )
        return None

    def load_text(
        self,
        kind: str,
        *,
        override_path: Path | None = None,
        template_name: str | None = None,
    ) -> str:
        path = self.resolve_path(
            kind,
            override_path=override_path,
            template_name=template_name,
        )
        if path is not None:
            return path.read_text(encoding="utf-8")

        default_name = self.template_names.get(kind, "")
        return BUILTIN_PERIODIC_TEMPLATES.get(default_name, "## Notes\n\n")


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Splits an optional leading YAML frontmatter block from markdown body."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            raw_yaml = "\n".join(lines[1:i])
            parsed = yaml.safe_load(raw_yaml) if raw_yaml.strip() else {}
            meta = parsed if isinstance(parsed, dict) else {}
            body = "\n".join(lines[i + 1 :]).lstrip("\r\n")
            return meta, body

    return {}, text


def _merge_str_list(first: list[str] | None, second: list[str] | None) -> list[str]:
    merged: list[str] = []
    for seq in (first or [], second or []):
        for item in seq:
            if item not in merged:
                merged.append(item)
    return merged


def merge_frontmatter(
    note_fm: NoteFrontmatter,
    template_meta: dict[str, Any],
) -> NoteFrontmatter:
    """Merges template frontmatter defaults with the note's NoteFrontmatter."""
    if not template_meta:
        return note_fm

    tpl = dict(template_meta)
    for protected in ("title", "created", "updated"):
        tpl.pop(protected, None)

    tpl_tags = tpl.pop("tags", None)
    tpl_links = tpl.pop("links", None)
    tpl_alias = tpl.pop("alias", tpl.pop("aliases", None))
    tpl_status = tpl.pop("status", None)

    note_data = note_fm.model_dump()
    # Preserve any existing extra/dynamic keys on note_fm, then apply template keys
    existing_extra = note_data.pop("extra", None) or {}
    if not isinstance(existing_extra, dict):
        existing_extra = {}

    merged_data = {
        **existing_extra,
        **note_data,
        **tpl,
        "status": note_fm.status or tpl_status or "active",
        "tags": _merge_str_list(
            tpl_tags if isinstance(tpl_tags, list) else None,
            note_fm.tags,
        ),
        "links": _merge_str_list(
            tpl_links if isinstance(tpl_links, list) else None,
            note_fm.links,
        ),
        "alias": _merge_str_list(
            tpl_alias if isinstance(tpl_alias, list) else None,
            note_fm.alias,
        ),
    }
    return NoteFrontmatter.model_validate(merged_data)


def render_body_tokens(
    body_template: str,
    ctx: RenderContext,
    registry: dict[str, TokenHandler] = TOKEN_REGISTRY,
) -> str:
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        handler = registry.get(key)
        if handler is None:
            return match.group(0)  # leave unknown/Obsidian tokens alone
        return handler(ctx)

    return _TOKEN_RE.sub(_replace, body_template)


def parse_template_arg(template: str | None) -> tuple[Path | None, str | None]:
    """Splits a CLI --template value into (override_path, template_name)."""
    if not template:
        return None, None

    candidate = Path(template).expanduser()
    looks_like_path = (
        template.startswith((".", "/", "~"))
        or ("/" in template or "\\" in template)
        or candidate.suffix.lower() == ".md"
        or candidate.is_file()
    )
    if looks_like_path:
        return candidate, None
    return None, template


def render_note_from_template(
    template_text: str,
    frontmatter: NoteFrontmatter,
    *,
    now: datetime,
    note_rel_path: Path,
    registry: dict[str, TokenHandler] = TOKEN_REGISTRY,
) -> str:
    template_meta, body_template = split_frontmatter(template_text)
    merged_fm = merge_frontmatter(frontmatter, template_meta)

    ctx = RenderContext(
        frontmatter=merged_fm,
        now=now,
        note_rel_path=note_rel_path,
    )
    body = render_body_tokens(body_template, ctx, registry=registry)
    return merged_fm.render_note(body)
