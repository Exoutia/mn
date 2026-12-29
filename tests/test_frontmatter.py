from datetime import datetime

import yaml

from mn.frontmatter import NoteFrontmatter, current_timestamp


def test_current_timestamp_is_iso_with_timezone_and_no_microseconds():
    ts = current_timestamp()
    parsed = datetime.fromisoformat(ts)

    assert parsed.tzinfo is not None
    assert parsed.microsecond == 0


def test_note_frontmatter_defaults():
    fm = NoteFrontmatter(title="Daily Scratchpad")

    assert fm.title == "Daily Scratchpad"
    assert fm.alias == []
    assert fm.tags == []
    assert fm.links == []
    assert fm.status == "draft"
    assert datetime.fromisoformat(fm.created).tzinfo is not None
    assert datetime.fromisoformat(fm.updated).tzinfo is not None


def test_note_frontmatter_allows_extra_fields_and_serializes_yaml():
    extra = {"rating": "5/5", "mood": "energized"}
    fm = NoteFrontmatter.model_validate(
        {
            "title": "Café Notes",
            "alias": ["coffee"],
            "tags": ["food", "ideas"],
            "links": ["[[Espresso]]"],
            "status": "active",
            **extra,
        }
    )

    block = fm.to_yaml()
    assert block.startswith("---\n")
    assert block.endswith("---\n")

    parsed = yaml.safe_load(block.split("---")[1])
    assert parsed["title"] == "Café Notes"
    assert parsed["alias"] == ["coffee"]
    assert parsed["tags"] == ["food", "ideas"]
    assert parsed["links"] == ["[[Espresso]]"]
    assert parsed["status"] == "active"
    assert parsed["rating"] == "5/5"
    assert parsed["mood"] == "energized"


def test_render_note_with_and_without_body():
    fm = NoteFrontmatter(title="Project Alpha", status="active")

    empty_doc = fm.render_note(add_title=True)
    assert empty_doc.endswith("\n# Project Alpha\n\n")

    with_body = fm.render_note("Initial thoughts.\n", add_title=True)
    assert with_body.startswith("---\n")
    assert "\n# Project Alpha\n\nInitial thoughts.\n" in with_body
