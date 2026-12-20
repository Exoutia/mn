from pathlib import Path

from mn.todos import extract_todos


def test_extract_todos_missing_dir(tmp_path: Path):
    assert extract_todos(tmp_path / "does-not-exist") == []


def test_extract_todos_skips_hidden_and_fences(tmp_path: Path):
    notes_dir = tmp_path / "notes"
    notes_dir.mkdir()

    # Hidden/template directory should be skipped
    hidden_dir = notes_dir / ".templates"
    hidden_dir.mkdir()
    (hidden_dir / "daily.md").write_text("- [ ] template todo\n", encoding="utf-8")
    # Regular note with fences, non-tasks, pending, and completed items
    (notes_dir / "project.md").write_text(
        """# Project
        Regular paragraph line.
        ```markdown
        - [ ] ignored inside fence
        ```
        ~~~
        - [x] ignored inside tilde fence
        ~~~
        - [ ] ship v1
            * [X] write docs""",
        encoding="utf-8",
    )

    pending = extract_todos(notes_dir)
    assert len(pending) == 1
    assert pending[0].path == Path("project.md")
    assert pending[0].line_no == 9
    assert pending[0].done is False
    assert pending[0].text == "ship v1"

    all_todos = extract_todos(notes_dir, include_done=True)
    assert [(t.line_no, t.done, t.text) for t in all_todos] == [
        (9, False, "ship v1"),
        (10, True, "write docs"),
    ]
