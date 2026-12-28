from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from mn.frontmatter import NoteFrontmatter
from mn.templates import (
    BUILTIN_PERIODIC_TEMPLATES,
    RenderContext,
    TemplatePathResolver,
    create_user_template,
    merge_frontmatter,
    parse_template_arg,
    render_body_tokens,
    render_note_from_template,
    seed_periodic_templates,
    split_frontmatter,
)


def _make_frontmatter(**overrides) -> NoteFrontmatter:
    defaults = {
        "title": "2026-12-27",
        "created": "2026-12-27T16:12:00+05:30",
        "updated": "2026-12-27T16:12:00+05:30",
        "tags": ["daily"],
        "links": [],
        "status": "active",
        "alias": ["27 Dec, 2026"],
    }
    defaults.update(overrides)
    return NoteFrontmatter(**defaults)


def test_seed_periodic_templates_is_non_destructive(tmp_path: Path) -> None:
    templates_dir = tmp_path / "templates"
    seed_periodic_templates(templates_dir)

    for filename, content in BUILTIN_PERIODIC_TEMPLATES.items():
        target = templates_dir / filename
        assert target.is_file()
        assert target.read_text(encoding="utf-8") == content

    custom_daily = templates_dir / "default-daily-note-template.md"
    custom_daily.write_text("## Custom\n\n", encoding="utf-8")

    seed_periodic_templates(templates_dir)
    assert custom_daily.read_text(encoding="utf-8") == "## Custom\n\n"


def test_resolver_precedence_and_override(tmp_path: Path) -> None:
    notes_dir = tmp_path / "Notes"
    user_tpl_dir = notes_dir / ".templates"
    default_tpl_dir = tmp_path / "config" / "templates"
    user_tpl_dir.mkdir(parents=True)
    default_tpl_dir.mkdir(parents=True)

    default_file = default_tpl_dir / "default-daily-note-template.md"
    user_file = user_tpl_dir / "default-daily-note-template.md"
    override_file = tmp_path / "custom.md"

    default_file.write_text("from default", encoding="utf-8")
    user_file.write_text("from user", encoding="utf-8")
    override_file.write_text("from override", encoding="utf-8")

    config = SimpleNamespace(
        notes_dir=notes_dir,
        user_templates=user_tpl_dir,
        default_templates=default_tpl_dir,
        daily_note_template_name="default-daily-note-template.md",
        weekly_note_template_name="default-weekly-note-template.md",
        monthly_note_template_name="default-monthly-note-template.md",
        yearly_note_template_name="default-yearly-note-template.md",
    )

    resolver = TemplatePathResolver.from_config(config)
    assert resolver.resolve_path("daily") == user_file
    assert resolver.load_text("daily") == "from user"

    assert resolver.resolve_path("daily", override_path=override_file) == override_file
    assert resolver.load_text("daily", override_path=override_file) == "from override"


def test_resolver_missing_override_raises(tmp_path: Path) -> None:
    resolver = TemplatePathResolver(
        user_templates=tmp_path / "user",
        default_templates=tmp_path / "default",
    )
    with pytest.raises(FileNotFoundError):
        resolver.resolve_path("daily", override_path=tmp_path / "missing.md")


def test_split_frontmatter_handles_missing_and_valid_blocks() -> None:
    meta, body = split_frontmatter("## Heading\n\nBody")
    assert meta == {}
    assert body == "## Heading\n\nBody"

    raw = "---\ntags:\n  - journal\nstatus: draft\n---\n\n## Notes\n\nHello"
    meta, body = split_frontmatter(raw)
    assert meta == {"tags": ["journal"], "status": "draft"}
    assert body == "## Notes\n\nHello"


def test_merge_frontmatter_protects_identity_and_deduplicates_lists() -> None:
    note_fm = _make_frontmatter(
        title="2026-12-27",
        tags=["daily", "work"],
        links=["[[MOC]]"],
        alias=["27 Dec, 2026"],
    )
    template_meta = {
        "title": "Hijacked Title",
        "created": "1999-01-01T00:00:00Z",
        "tags": ["template-tag", "daily"],
        "links": ["[[MOC]]", "[[Inbox]]"],
        "aliases": ["Today", "27 Dec, 2026"],
        "review": True,
    }

    merged = merge_frontmatter(note_fm, template_meta)
    assert merged.title == "2026-12-27"
    assert merged.created == "2026-12-27T16:12:00+05:30"
    assert merged.tags == ["template-tag", "daily", "work"]
    assert merged.links == ["[[MOC]]", "[[Inbox]]"]
    assert merged.alias == ["Today", "27 Dec, 2026"]


def test_render_body_tokens_preserves_unknown_and_supports_custom_registry() -> None:
    fm = _make_frontmatter()
    now = datetime(2026, 12, 27, 16, 12, tzinfo=UTC)
    ctx = RenderContext(
        frontmatter=fm,
        now=now,
        note_rel_path=Path("journal/daily/2026/12/2026-12-27.md"),
    )

    body = render_body_tokens(
        "{{ date }} {{ time }} {{ unknown_token }} {{ vault_tag }}",
        ctx,
        registry={
            "date": lambda c: c.now.strftime("%Y-%m-%d"),
            "time": lambda c: c.now.strftime("%H:%M"),
            "vault_tag": lambda c: f"#{c.frontmatter.title}",
        },
    )
    assert body == "2026-12-27 16:12 {{ unknown_token }} #2026-12-27"


def test_render_note_from_template_merges_frontmatter_and_renders_body() -> None:
    fm = _make_frontmatter(tags=["daily"])
    now = datetime(2026, 12, 27, 16, 12, tzinfo=UTC)
    template_text = "---\ntags:\n  - log\n---\n## {{curr_time}}\n\nFolder: {{folder}}\n"

    rendered = render_note_from_template(
        template_text,
        fm,
        now=now,
        note_rel_path=Path("journal/daily/2026/12/2026-12-27.md"),
    )

    assert "## 16:12" in rendered
    assert "Folder: journal/daily/2026/12" in rendered
    assert "log" in rendered
    assert "daily" in rendered


def test_resolver_falls_back_to_builtin_template(tmp_path: Path) -> None:
    resolver = TemplatePathResolver(
        user_templates=tmp_path / "user",
        default_templates=tmp_path / "default",
        template_names={"daily": "default-daily-note-template.md"},
    )
    assert resolver.resolve_path("daily") is None
    assert resolver.load_text("daily") == "## {{time}}\n\n## Notes\n\n"


def test_split_frontmatter_handles_unclosed_fence_and_empty_yaml() -> None:
    unclosed = "---\ntags: [daily]\nNo closing fence"
    assert split_frontmatter(unclosed) == ({}, unclosed)

    empty_fm = "---\n---\nBody"
    assert split_frontmatter(empty_fm) == ({}, "Body")


def test_merge_frontmatter_empty_template_meta_returns_original() -> None:
    fm = _make_frontmatter()
    assert merge_frontmatter(fm, {}) is fm


def test_parse_template_arg_distinguishes_names_and_paths(tmp_path: Path) -> None:
    assert parse_template_arg(None) == (None, None)
    assert parse_template_arg("project") == (None, "project")
    assert parse_template_arg("project.md") == (Path("project.md"), None)
    assert parse_template_arg("./templates/project.md") == (
        Path("./templates/project.md"),
        None,
    )
    assert parse_template_arg("subdir/project") == (Path("subdir/project"), None)

    existing = tmp_path / "standalone_tpl"
    existing.write_text("# Spec\n", encoding="utf-8")
    assert parse_template_arg(str(existing)) == (existing, None)


def test_create_user_template_creates_and_protects_overwrite(tmp_path: Path) -> None:
    tpl_dir = tmp_path / "templates"

    created = create_user_template(tpl_dir, "project")
    assert created == tpl_dir / "project.md"
    assert created.is_file()
    assert "{{title}}" in created.read_text(encoding="utf-8")

    with pytest.raises(FileExistsError):
        create_user_template(tpl_dir, "project")

    overwritten = create_user_template(
        tpl_dir,
        "project.md",
        content="# Custom Project\n",
        overwrite=True,
    )
    assert overwritten == tpl_dir / "project.md"
    assert overwritten.read_text(encoding="utf-8") == "# Custom Project\n"


def test_resolver_named_template_precedence_and_missing_error(tmp_path: Path) -> None:
    user_dir = tmp_path / "user"
    default_dir = tmp_path / "default"
    user_dir.mkdir()
    default_dir.mkdir()

    (default_dir / "project.md").write_text("default project", encoding="utf-8")
    resolver = TemplatePathResolver(
        user_templates=user_dir, default_templates=default_dir
    )

    assert (
        resolver.resolve_path("note", template_name="project")
        == default_dir / "project.md"
    )
    assert resolver.load_text("note", template_name="project") == "default project"

    user_project = user_dir / "project.md"
    user_project.write_text("user project", encoding="utf-8")
    assert resolver.resolve_path("note", template_name="project") == user_project
    assert resolver.load_text("note", template_name="project") == "user project"

    with pytest.raises(FileNotFoundError, match="missing-tpl"):
        resolver.resolve_path("note", template_name="missing-tpl")
