from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from .config import ENTITY_DIRS, EntityType, KNOWLEDGE_GRAPH_RELATIVE_DIR, SCHEMA_RELATIVE_PATH, WINDOWS_RESERVED_NAMES
from .frontmatter import read_markdown, write_markdown

STOP_WORDS = {
    "a",
    "an",
    "the",
    "of",
    "for",
    "in",
    "on",
    "with",
    "via",
    "and",
    "to",
    "by",
    "is",
    "are",
    "from",
    "that",
    "this",
    "using",
}

INVALID_WINDOWS_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WIKILINK_RE = re.compile(r"^\[\[([^\]|]+)(?:\|[^\]]+)?\]\]$")


def _root(vault_root: str | Path) -> Path:
    return Path(vault_root).resolve()


def _today() -> str:
    return date.today().isoformat()


def _entity_value(entity_type: EntityType | str) -> str:
    value = entity_type.value if isinstance(entity_type, EntityType) else str(entity_type)
    if value not in ENTITY_DIRS:
        raise ValueError(f"unknown entity type: {value}")
    return value


def slugify(title: str) -> str:
    """Create a Windows-safe lowercase ASCII slug from a title."""
    normalized = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    words = re.findall(r"[a-z0-9]+", normalized.lower())
    keywords = [word for word in words if word not in STOP_WORDS]
    if not keywords:
        keywords = words
    slug = "-".join(keywords[:8]) or "untitled"
    return validate_slug(slug)


def validate_slug(slug: str) -> str:
    if not isinstance(slug, str) or not slug.strip():
        raise ValueError("slug must be a non-empty string")
    cleaned = slug.strip()
    if cleaned in {".", ".."}:
        raise ValueError("slug cannot be . or ..")
    if INVALID_WINDOWS_CHARS_RE.search(cleaned):
        raise ValueError(f"slug contains Windows-unsafe characters: {slug!r}")
    if cleaned[-1] in {".", " "}:
        raise ValueError("slug cannot end with a dot or space")
    stem = cleaned.split(".", 1)[0].upper()
    if stem in WINDOWS_RESERVED_NAMES:
        raise ValueError(f"slug uses a Windows reserved device name: {slug!r}")
    return cleaned


def _ensure_inside(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"path escapes vault root: {path}") from exc
    return resolved


def entity_base_dir(vault_root: str | Path, entity_type: EntityType | str) -> Path:
    return _root(vault_root) / ENTITY_DIRS[_entity_value(entity_type)]


def knowledge_graph_dir(vault_root: str | Path) -> Path:
    path = _root(vault_root) / KNOWLEDGE_GRAPH_RELATIVE_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def iter_entity_files(vault_root: str | Path, entity_type: EntityType | str | None = None) -> Iterable[Path]:
    root = _root(vault_root)
    items = [_entity_value(entity_type)] if entity_type else list(ENTITY_DIRS)
    for value in items:
        base = root / ENTITY_DIRS[value]
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.md")):
            if path.name.startswith("."):
                continue
            rel_parts = set(path.relative_to(root).parts)
            if "99_Templates" in rel_parts or "KnowledgeGraph" in rel_parts:
                continue
            yield path


def id_for_path(vault_root: str | Path, path: str | Path) -> str:
    root = _root(vault_root)
    resolved = _ensure_inside(root, Path(path))
    for entity_type, rel_dir in ENTITY_DIRS.items():
        base = (root / rel_dir).resolve()
        try:
            resolved.relative_to(base)
        except ValueError:
            continue
        return f"{entity_type}/{resolved.stem}"
    raise ValueError(f"path is not in an entity directory: {path}")


def _clean_link_name(name: str) -> str:
    text = str(name).strip()
    match = WIKILINK_RE.match(text)
    if match:
        text = match.group(1).strip()
    if "/" in text and not text.endswith(".md"):
        text = text.split("/", 1)[-1]
    return text.strip()


def find_entity_path(vault_root: str | Path, path_or_id: str | Path) -> Path:
    root = _root(vault_root)
    raw = Path(path_or_id) if not isinstance(path_or_id, Path) else path_or_id
    if raw.is_absolute() or raw.suffix == ".md" or str(path_or_id).startswith("wiki"):
        candidate = raw if raw.is_absolute() else root / raw
        if candidate.exists():
            return _ensure_inside(root, candidate)

    text = str(path_or_id).strip()
    if "/" in text:
        entity_type, slug = text.split("/", 1)
        if entity_type in ENTITY_DIRS:
            validate_slug(slug)
            for path in iter_entity_files(root, entity_type):
                if path.stem == slug:
                    return path
            raise FileNotFoundError(f"entity not found: {text}")

    resolved = wikilink_resolve(root, text)
    return Path(resolved["path"])


def default_entity_dir(vault_root: str | Path, entity_type: EntityType | str, fields: dict[str, Any] | None = None) -> Path:
    value = _entity_value(entity_type)
    base = entity_base_dir(vault_root, value)
    fields = fields or {}
    if value == EntityType.PAPER.value:
        year = fields.get("year") or date.today().year
        return base / str(year)
    return base


def _default_frontmatter(entity_type: str, title: str, slug: str) -> dict[str, Any]:
    today = _today()
    return {
        "id": f"{entity_type}/{slug}",
        "title": title,
        "type": entity_type,
        "status": "seed",
        "created": today,
        "updated": today,
        "aliases": [],
        "tags": [],
        "summary": None,
        "confidence": "medium",
        "review_after": None,
    }


def create_entity(
    vault_root: str | Path,
    entity_type: EntityType | str,
    title: str,
    fields: dict[str, Any] | None = None,
    body: str | None = None,
) -> dict[str, Any]:
    value = _entity_value(entity_type)
    fields = dict(fields or {})
    slug = validate_slug(str(fields.pop("slug", "") or slugify(title)))
    target_dir = default_entity_dir(vault_root, value, fields)
    path = target_dir / f"{slug}.md"
    root = _root(vault_root)
    _ensure_inside(root, path)
    if path.exists():
        raise FileExistsError(f"entity already exists: {path}")

    frontmatter = _default_frontmatter(value, title, slug)
    frontmatter.update(fields)
    frontmatter["id"] = f"{value}/{slug}"
    frontmatter["title"] = title
    frontmatter["type"] = value
    frontmatter.setdefault("created", _today())
    frontmatter["updated"] = _today()

    content_body = body if body is not None else f"# {title}\n\n"
    write_markdown(path, frontmatter, content_body)
    return {"status": "ok", "id": frontmatter["id"], "path": str(path), "frontmatter": frontmatter}


def entity_read(vault_root: str | Path, path_or_id: str | Path) -> dict[str, Any]:
    path = find_entity_path(vault_root, path_or_id)
    frontmatter, body = read_markdown(path)
    return {"id": frontmatter.get("id") or id_for_path(vault_root, path), "path": str(path), "frontmatter": frontmatter, "body": body}


def entity_update(
    vault_root: str | Path,
    path_or_id: str | Path,
    fields: dict[str, Any] | None = None,
    append_fields: dict[str, list[Any]] | None = None,
) -> dict[str, Any]:
    path = find_entity_path(vault_root, path_or_id)
    frontmatter, body = read_markdown(path)
    old = dict(frontmatter)
    for key, value in (fields or {}).items():
        frontmatter[key] = value
    for key, values in (append_fields or {}).items():
        existing = frontmatter.get(key)
        if not isinstance(existing, list):
            existing = [] if existing in (None, "") else [existing]
        for value in values:
            if value not in existing:
                existing.append(value)
        frontmatter[key] = existing
    frontmatter["updated"] = _today()
    write_markdown(path, frontmatter, body)
    return {"status": "ok", "id": frontmatter.get("id") or id_for_path(vault_root, path), "path": str(path), "old": old, "frontmatter": frontmatter}


def _as_lower_set(values: list[str] | tuple[str, ...] | set[str] | None) -> set[str]:
    return {str(value).lower() for value in values or []}


def entity_find(
    vault_root: str | Path,
    entity_type: EntityType | str | None = None,
    query: str | None = None,
    tags: list[str] | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    query_l = query.lower() if query else None
    wanted_tags = _as_lower_set(tags)
    results: list[dict[str, Any]] = []
    for path in iter_entity_files(vault_root, entity_type):
        frontmatter, body = read_markdown(path)
        haystack = "\n".join(
            str(part)
            for part in [
                path.stem,
                frontmatter.get("title", ""),
                " ".join(str(alias) for alias in frontmatter.get("aliases", []) or []),
                frontmatter.get("summary", ""),
                body,
            ]
        ).lower()
        if query_l and query_l not in haystack:
            continue
        actual_tags = _as_lower_set(frontmatter.get("tags") if isinstance(frontmatter.get("tags"), list) else [])
        if wanted_tags and not wanted_tags.issubset(actual_tags):
            continue
        item = {"id": frontmatter.get("id") or id_for_path(vault_root, path), "path": str(path), **frontmatter}
        results.append(item)
        if len(results) >= limit:
            break
    return results


def wikilink_resolve(vault_root: str | Path, name: str) -> dict[str, Any]:
    target = _clean_link_name(name)
    target_l = target.lower()
    for path in iter_entity_files(vault_root):
        frontmatter, _ = read_markdown(path)
        names = [path.stem, str(frontmatter.get("title", ""))]
        aliases = frontmatter.get("aliases", []) or []
        if isinstance(aliases, list):
            names.extend(str(alias) for alias in aliases)
        if any(candidate.lower() == target_l for candidate in names if candidate):
            return {
                "id": frontmatter.get("id") or id_for_path(vault_root, path),
                "path": str(path),
                "title": frontmatter.get("title") or path.stem,
                "type": frontmatter.get("type") or id_for_path(vault_root, path).split("/", 1)[0],
            }
    raise FileNotFoundError(f"wikilink target not found: {name}")


def _count_jsonl(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def vault_stats(vault_root: str | Path) -> dict[str, Any]:
    root = _root(vault_root)
    entities = {entity_type: sum(1 for _ in iter_entity_files(root, entity_type)) for entity_type in ENTITY_DIRS}
    raw_inbox = root / "raw" / "00_Inbox"
    raw_count = 0
    if raw_inbox.exists():
        raw_count = sum(1 for item in raw_inbox.rglob("*") if item.is_file() and item.name != ".gitkeep")
    graph = knowledge_graph_dir(root)
    return {
        "vault_root": str(root),
        "entities": entities,
        "raw_inbox_files": raw_count,
        "manual_edges": _count_jsonl(graph / "edges.jsonl"),
        "projected_edges": _count_jsonl(graph / "projected_edges.jsonl"),
    }


def schema_get(vault_root: str | Path) -> dict[str, Any]:
    schema_path = _root(vault_root) / SCHEMA_RELATIVE_PATH
    if not schema_path.exists():
        return {"schema_path": str(schema_path), "entity_types": list(ENTITY_DIRS), "required": [], "conditional_required": {}}
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    properties = schema.get("properties", {})
    conditional_required: dict[str, list[str]] = {}
    for rule in schema.get("allOf", []) or []:
        if not isinstance(rule, dict):
            continue
        condition = rule.get("if", {})
        then = rule.get("then", {})
        entity_type = condition.get("properties", {}).get("type", {}).get("const")
        required = then.get("required", [])
        if entity_type and isinstance(required, list):
            conditional_required[str(entity_type)] = [str(field) for field in required]
    return {
        "schema_path": str(schema_path),
        "entity_types": properties.get("type", {}).get("enum", list(ENTITY_DIRS)),
        "status_values": properties.get("status", {}).get("enum", []),
        "required": schema.get("required", []),
        "conditional_required": conditional_required,
    }
