from pathlib import Path

import pytest
from pydantic import ValidationError

from mn.todos_app_command import Todo, extract_todos


def test_todo_model_is_frozen_and_validates_fields():
    todo = Todo(path=Path("inbox.md"), line_no=3, done=False, text="Buy coffee")

    assert todo.path == Path("inbox.md")
    assert todo.line_no == 3
    assert todo.done is False
    assert todo.text == "Buy coffee"

    with pytest.raises(ValidationError):
        todo.done = True  # type: ignore[misc]

    with pytest.raises(ValidationError):
        Todo(path=Path("inbox.md"), line_no=0, done=False, text="Invalid line")

    with pytest.raises(ValidationError):
        Todo(path=Path("inbox.md"), line_no=1, done=False, text="")


def test_extract_todos_missing_directory_returns_empty(tmp_path: Path):
    missing = tmp_path / "does_not_exist"
    assert extract_todos(missing) == []
    assert extract_todos(missing, include_done=True) == []


def test_extract_todos_pending_and_include_done(tmp_path: Path):
    (tmp_path / "a.md").write_text(
        "# A\n- [ ] Task one\n- [x] Done lowercase\n* [X] Done uppercase\n+ [ ] Task two\n",
        encoding="utf-8",
    )

    pending = extract_todos(tmp_path)
    assert [(t.line_no, t.done, t.text) for t in pending] == [
        (2, False, "Task one"),
        (5, False, "Task two"),
    ]

    all_todos = extract_todos(tmp_path, include_done=True)
    assert [(t.line_no, t.done, t.text) for t in all_todos] == [
        (2, False, "Task one"),
        (3, True, "Done lowercase"),
        (4, True, "Done uppercase"),
        (5, False, "Task two"),
    ]


def test_extract_todos_skips_fenced_blocks_and_dot_directories(tmp_path: Path):
    nested = tmp_path / "projects"
    nested.mkdir()
    hidden = tmp_path / ".templates"
    hidden.mkdir()

    (nested / "spec.md").write_text(
        "```markdown\n- [ ] Fenced backtick task\n```\n"
        "~~~\n- [ ] Fenced tilde task\n~~~\n"
        "  - [ ] Indented real task\n",
        encoding="utf-8",
    )
    (hidden / "template.md").write_text(
        "- [ ] Template task\n",
        encoding="utf-8",
    )

    todos = extract_todos(tmp_path, include_done=True)
    assert todos == [
        Todo(
            path=Path("projects/spec.md"),
            line_no=7,
            done=False,
            text="Indented real task",
        )
    ]


def test_extract_todos_deterministic_file_order(tmp_path: Path):
    (tmp_path / "z.md").write_text("- [ ] Z task\n", encoding="utf-8")
    (tmp_path / "a.md").write_text("- [ ] A task\n", encoding="utf-8")

    todos = extract_todos(tmp_path)
    assert [t.path for t in todos] == [Path("a.md"), Path("z.md")]
