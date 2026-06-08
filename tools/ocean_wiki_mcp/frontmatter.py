from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

FRONTMATTER_BOUNDARY = "---"


def loads_markdown(markdown: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter from a Markdown document.

    Returns an empty metadata dict when frontmatter is absent.
    """
    if not markdown.startswith(FRONTMATTER_BOUNDARY):
        return {}, markdown

    lines = markdown.splitlines(keepends=True)
    if not lines or lines[0].strip() != FRONTMATTER_BOUNDARY:
        return {}, markdown

    end_index: int | None = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == FRONTMATTER_BOUNDARY:
            end_index = index
            break

    if end_index is None:
        return {}, markdown

    yaml_text = "".join(lines[1:end_index])
    body = "".join(lines[end_index + 1 :])
    loaded = yaml.safe_load(yaml_text) if yaml_text.strip() else {}
    if loaded is None:
        loaded = {}
    if not isinstance(loaded, dict):
        raise ValueError("frontmatter must be a YAML mapping")
    return loaded, body.lstrip("\r\n")


def dumps_frontmatter(frontmatter: dict[str, Any], body: str) -> str:
    """Serialize frontmatter and Markdown body."""
    yaml_text = yaml.safe_dump(
        frontmatter,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
    )
    normalized_body = body if body.endswith("\n") else f"{body}\n"
    return f"---\n{yaml_text}---\n\n{normalized_body}"


def read_markdown(path: Path) -> tuple[dict[str, Any], str]:
    return loads_markdown(path.read_text(encoding="utf-8"))


def write_markdown(path: Path, frontmatter: dict[str, Any], body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps_frontmatter(frontmatter, body), encoding="utf-8")
