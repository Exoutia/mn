import re
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from mn.frontmatter import NoteFrontmatter

BUILTIN_PERIODIC_TEMPLATES: dict[str, str] = {
    "default-daily-note-template.md": "## {{time}}\n\n## Notes\n\n",
    "default-weekly-note-template.md": "## Goals\n\n- [ ]\n\n## Review\n\n",
    "default-monthly-note-template.md": "## Highlights\n\n## Notes\n\n",
    "default-yearly-note-template.md": "## Themes\n\n## Notes\n\n",
}


def seed_periodic_templates(templates_dir: Path) -> Path:
    """Create starter periodic templates once without overwriting edits."""
    templates_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in BUILTIN_PERIODIC_TEMPLATES.items():
        target = templates_dir / filename
        if not target.exists():
            target.write_text(content, encoding="utf-8")
    return templates_dir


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

    def resolve_path(
        self,
        kind: str,
        *,
        override_path: Path | None = None,
        template_name: str | None = None,
    ) -> Path | None:
        if override_path is not None:
            resolved_override = Path(override_path)
            if not resolved_override.is_file():
                raise FileNotFoundError(f"Template not found: {resolved_override}")
            return resolved_override

        name = template_name or self.template_names.get(kind)
        if not name:
            return None

        for folder in (self.user_templates, self.default_templates):
            candidate = folder / name
            if candidate.is_file():
                return candidate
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


_TOKEN_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

BUILTIN_PERIODIC_TEMPLATES: dict[str, str] = {
    "default-daily-note-template.md": "## curr_time\n\n{{time}}\n\n## Notes\n\n",
    "default-weekly-note-template.md": "## Goals\n\n- [ ]\n\n## Review\n\n",
    "default-monthly-note-template.md": "## Highlights\n\n## Notes\n\n",
    "default-yearly-note-template.md": "## Themes\n\n## Notes\n\n",
}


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
    # Never let a template hijack identity or timestamps of the new note
    for protected in ("title", "created", "updated"):
        tpl.pop(protected, None)

    tpl_tags = tpl.pop("tags", None)
    tpl_links = tpl.pop("links", None)
    tpl_alias = tpl.pop("alias", tpl.pop("aliases", None))
    tpl_status = tpl.pop("status", None)

    note_data = note_fm.model_dump()
    extra = {**note_data.get("extra", {}), **tpl}

    merged_data = {
        **note_data,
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
        "extra": extra,
    }
    return NoteFrontmatter.model_validate(merged_data)


def render_note_from_template(
    template_text: str,
    frontmatter: NoteFrontmatter,
    *,
    now: datetime,
    note_rel_path: Path,
) -> str:
    template_meta, body_template = split_frontmatter(template_text)
    merged_fm = merge_frontmatter(frontmatter, template_meta)

    context = {
        "title": merged_fm.title,
        "status": merged_fm.status,
        "created": merged_fm.created,
        "updated": merged_fm.updated,
        "tags": ", ".join(merged_fm.tags),
        "aliases": ", ".join(merged_fm.alias or []),
        "links": ", ".join(merged_fm.links),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M"),
        "curr_time": now.strftime("%H:%M"),
        "path": note_rel_path.as_posix(),
        "folder": ""
        if note_rel_path.parent == Path(".")
        else note_rel_path.parent.as_posix(),
    }
    body = _TOKEN_RE.sub(
        lambda m: context.get(m.group(1), m.group(0)),
        body_template,
    )
    return merged_fm.render_note(body)
