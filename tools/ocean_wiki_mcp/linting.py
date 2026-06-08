from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import VALID_EDGE_TYPES
from .frontmatter import read_markdown
from .graph import load_edges
from .vault import find_entity_path, iter_entity_files, knowledge_graph_dir, schema_get, validate_slug, wikilink_resolve

WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
OCEAN_SPECIFIC_PAPER_FIELDS = {
    "domain",
    "topic",
    "ocean_basin",
    "sea_region",
    "depth_range_m",
    "study_period",
    "data_type",
    "variables",
}


def _issue(level: str, category: str, file: str, message: str) -> dict[str, str]:
    return {"level": level, "category": category, "file": file, "message": message}


def _node_exists(vault_root: str | Path, node_id: str) -> bool:
    try:
        find_entity_path(vault_root, node_id)
        return True
    except (FileNotFoundError, ValueError):
        return False


def _is_non_ocean_reference(frontmatter: dict[str, Any]) -> bool:
    if frontmatter.get("ocean_relevance") is False:
        return True
    domain = str(frontmatter.get("domain", "")).strip().lower()
    return domain in {"non-ocean", "non_ocean", "not-ocean", "not_ocean", "general", "other"}


def vault_lint(vault_root: str | Path) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    schema = schema_get(vault_root)
    required = set(schema.get("required", []))
    conditional_required = schema.get("conditional_required", {}) or {}

    for path in iter_entity_files(vault_root):
        rel = str(Path(path).relative_to(Path(vault_root)))
        try:
            validate_slug(path.stem)
        except ValueError as exc:
            issues.append(_issue("red", "invalid-slug", rel, str(exc)))
        frontmatter, body = read_markdown(path)
        if not frontmatter:
            issues.append(_issue("red", "missing-frontmatter", rel, "Missing YAML frontmatter"))
            continue
        for field in sorted(required):
            if field not in frontmatter:
                issues.append(_issue("red", "missing-field", rel, f"Missing required field: {field}"))
        entity_type = str(frontmatter.get("type", ""))
        for field in sorted(conditional_required.get(entity_type, [])):
            if entity_type == "paper" and _is_non_ocean_reference(frontmatter) and field in OCEAN_SPECIFIC_PAPER_FIELDS:
                continue
            if field not in frontmatter:
                issues.append(_issue("red", "missing-field", rel, f"Missing required field: {field}"))
        for match in WIKILINK_RE.finditer(body):
            target = match.group(1).strip()
            try:
                wikilink_resolve(vault_root, target)
            except FileNotFoundError:
                issues.append(_issue("yellow", "broken-wikilink", rel, f"[[{target}]] target not found"))

    for index, edge in enumerate(load_edges(vault_root, include_projected=True), start=1):
        file_label = "graph edges"
        edge_type = str(edge.get("type", ""))
        if edge_type not in VALID_EDGE_TYPES:
            issues.append(_issue("yellow", "unknown-edge-type", file_label, f"Unknown edge type: {edge_type}"))
        for endpoint in ("from", "to"):
            node_id = str(edge.get(endpoint, ""))
            if node_id and not _node_exists(vault_root, node_id):
                issues.append(_issue("yellow", "dangling-edge", file_label, f"line {index}: {endpoint}={node_id!r} not found"))

    counts = {
        "red": sum(1 for issue in issues if issue["level"] == "red"),
        "yellow": sum(1 for issue in issues if issue["level"] == "yellow"),
        "blue": sum(1 for issue in issues if issue["level"] == "blue"),
    }
    report_path = knowledge_graph_dir(vault_root) / "lint_report.json"
    report = {**counts, "issues": issues}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "ok", **counts, "issues": issues, "report_path": str(report_path)}
