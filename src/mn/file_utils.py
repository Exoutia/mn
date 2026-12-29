import re
import subprocess
from pathlib import Path

import typer

from mn.config import get_editor_cmd


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "untitled"


def open_or_print(file_path: Path, no_open: bool) -> None:
    """Open a note in the configured editor, or print its path when --no-open is set."""
    if no_open:
        typer.echo(str(file_path))
        return

    cmd = [*get_editor_cmd(), str(file_path)]
    subprocess.run(cmd, check=False)
