from datetime import datetime

import yaml
from pydantic import BaseModel, ConfigDict, Field


def current_timestamp() -> str:
    """Returns local ISO-8601 datetime without microseconds (e.g. 2026-12-19T15:30:00+05:30)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


class NoteFrontmatter(BaseModel):
    model_config = ConfigDict(extra="allow")

    title: str
    created: str = Field(default_factory=current_timestamp)
    alias: list[str] | None = Field(default_factory=list)
    updated: str = Field(default_factory=current_timestamp)
    tags: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)
    status: str = "draft"

    def to_yaml(self) -> str:
        """Serializes standard + custom metadata into a valid YAML frontmatter block."""
        yaml_body = yaml.safe_dump(
            self.model_dump(),
            sort_keys=False,
            allow_unicode=True,
        )
        return f"---\n{yaml_body}---\n"

    def render_note(self, body: str = "", add_title: bool = False) -> str:
        """Returns the complete Markdown file content (frontmatter + H1 + body)."""
        """add_title: this option allows to add title from the frontmatter as # title of frontmatter. default it is set to false"""
        if add_title:
            return f"{self.to_yaml()}\n# {self.title}\n\n{body}"
        else:
            return f"{self.to_yaml()}\n{body}"
