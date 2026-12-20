import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

TASK_RE = re.compile(r"^\s*[-*+]\s+\[(?P<state>[ xX])\]\s+(?P<text>.+?)\s*$")


class Todo(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: Path  # relative to notes_dir
    line_no: int = Field(ge=1)
    done: bool = False
    text: str = Field(min_length=1)


def _is_skipped(rel_path: Path) -> bool:
    return any(part.startswith(".") for part in rel_path.parts)


def extract_todos(notes_dir: Path, *, include_done: bool = False) -> list[Todo]:
    """Extract and validate task checkboxes from Markdown notes."""
    if not notes_dir.exists():
        return []

    todos: list[Todo] = []
    for file_path in sorted(notes_dir.rglob("*.md")):
        rel_path = file_path.relative_to(notes_dir)
        if _is_skipped(rel_path):
            continue

        in_fence = False
        for line_no, raw_line in enumerate(
            file_path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            stripped = raw_line.lstrip()
            if stripped.startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence:
                continue

            match = TASK_RE.match(raw_line)
            if not match:
                continue

            done = match.group("state").lower() == "x"
            if done and not include_done:
                continue

            todos.append(
                Todo(
                    path=rel_path,
                    line_no=line_no,
                    done=done,
                    text=match.group("text"),
                )
            )

    return todos
