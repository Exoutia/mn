import yaml

from mn.frontmatter import NoteFrontmatter


def test_frontmatter_defaults_and_yaml_output():
    fm = NoteFrontmatter(title="Simple Note")
    rendered = fm.render_note(body="Hello world")

    assert rendered.startswith("---\n")
    assert "\n# Simple Note\n\nHello world" in rendered

    # Parse back with PyYAML to ensure valid YAML syntax
    yaml_block = rendered.split("---")[1]
    parsed = yaml.safe_load(yaml_block)

    assert parsed["title"] == "Simple Note"
    assert parsed["status"] == "draft"
    assert parsed["tags"] == []
    assert parsed["links"] == []
    assert "T" in parsed["created"]


def test_frontmatter_custom_fields_and_special_characters():
    fm = NoteFrontmatter.model_validate(
        {
            "title": "Meeting: Q4 & Planning",
            "tags": ["work", "planning"],
            "links": ["https://example.com", "[[roadmap]]"],
            "status": "active",
            "project": "mn",
            "priority": "high",
        }
    )
    yaml_block = fm.to_yaml().split("---")[1]
    parsed = yaml.safe_load(yaml_block)

    assert parsed["title"] == "Meeting: Q4 & Planning"
    assert parsed["tags"] == ["work", "planning"]
    assert parsed["links"] == ["https://example.com", "[[roadmap]]"]
    assert parsed["project"] == "mn"
    assert parsed["priority"] == "high"
