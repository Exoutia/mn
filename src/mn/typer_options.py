from typing import Annotated

import typer

LinkOption = Annotated[
    list[str] | None,
    typer.Option(
        "--link", "-l", help="Add reference URLs or [[wiki-links]] (repeatable)"
    ),
]

TemplateOption = Annotated[
    str | None,
    typer.Option(
        "--template",
        "-t",
        help="Personal template name (e.g. 'project') or path to a .md file.",
    ),
]

AliasOption = Annotated[
    list[str] | None,
    typer.Option(
        "--alias",
        help="Add an alias for this file for better remembering and searching in this file",
    ),
]

MetaOption = Annotated[
    list[str] | None,
    typer.Option("--meta", "-m", help="Custom metadata as key=value (repeatable)"),
]

TagOption = Annotated[
    list[str] | None,
    typer.Option("--tag", help="Add tags (repeatable)"),
]

StatusOption = Annotated[
    str,
    typer.Option("--status", "-s", help="Note status (e.g., active, draft, archived)"),
]

NoOpenOption = Annotated[
    bool,
    typer.Option("--no-open", help="Create the note without opening your editor."),
]


def parse_custom_meta(meta_items: list[str] | None) -> dict[str, str]:
    """Parse repeatable key=value metadata strings into a dictionary."""
    if not meta_items:
        return {}

    parsed: dict[str, str] = {}
    for item in meta_items:
        if "=" not in item:
            raise typer.BadParameter(
                f"Metadata '{item}' must be in 'key=value' format."
            )
        key, value = item.split("=", 1)
        key = key.strip()
        if not key:
            raise typer.BadParameter(f"Metadata '{item}' must have a non-empty key.")
        parsed[key] = value.strip()
    return parsed
