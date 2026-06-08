from __future__ import annotations

import json
from collections import defaultdict, deque
from datetime import date
from pathlib import Path
from typing import Any

from .config import CONFIDENCE_VALUES, ENTITY_FIELD_TO_TYPE, FIELD_TO_EDGE_TYPE, SYMMETRIC_EDGE_TYPES, VALID_EDGE_TYPES
from .frontmatter import read_markdown
from .vault import id_for_path, iter_entity_files, knowledge_graph_dir, validate_slug


def _today() -> str:
    return date.today().isoformat()


def _edge_path(vault_root: str | Path) -> Path:
    return knowledge_graph_dir(vault_root) / "edges.jsonl"


def _projected_path(vault_root: str | Path) -> Path:
    return knowledge_graph_dir(vault_root) / "projected_edges.jsonl"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
    return rows


def load_edges(vault_root: str | Path, include_projected: bool = True) -> list[dict[str, Any]]:
    rows = _load_jsonl(_edge_path(vault_root))
    if include_projected:
        rows.extend(_load_jsonl(_projected_path(vault_root)))
    return rows


def _canonical(from_id: str, to_id: str, edge_type: str) -> tuple[str, str, bool]:
    if edge_type in SYMMETRIC_EDGE_TYPES:
        left, right = sorted([from_id, to_id])
        return left, right, True
    return from_id, to_id, False


def _edge_key(edge: dict[str, Any]) -> tuple[str, str, str]:
    edge_type = str(edge.get("type", ""))
    return (*_canonical(str(edge.get("from", "")), str(edge.get("to", "")), edge_type)[:2], edge_type)


def _validate_id(node_id: str) -> None:
    if "/" not in node_id:
        raise ValueError(f"node id must be <type>/<slug>: {node_id}")
    _, slug = node_id.split("/", 1)
    validate_slug(slug)


def edge_add(
    vault_root: str | Path,
    from_id: str,
    to_id: str,
    type: str,
    evidence: str | None = None,
    confidence: str | None = None,
) -> dict[str, Any]:
    if type not in VALID_EDGE_TYPES:
        raise ValueError(f"unknown edge type: {type}")
    if confidence and confidence not in CONFIDENCE_VALUES:
        raise ValueError(f"unknown confidence: {confidence}")
    _validate_id(from_id)
    _validate_id(to_id)
    from_id, to_id, symmetric = _canonical(from_id, to_id, type)

    path = _edge_path(vault_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    target_key = (from_id, to_id, type)
    for edge in _load_jsonl(path):
        if _edge_key(edge) == target_key:
            return {"status": "exists", "edge": edge}

    edge: dict[str, Any] = {"from": from_id, "to": to_id, "type": type, "date": _today()}
    if evidence:
        edge["evidence"] = evidence
    if confidence:
        edge["confidence"] = confidence
    if symmetric:
        edge["symmetric"] = True
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(edge, ensure_ascii=False) + "\n")
    return {"status": "ok", "edge": edge}


def edge_query(
    vault_root: str | Path,
    node_id: str,
    depth: int = 1,
    direction: str = "both",
    edge_types: list[str] | None = None,
) -> dict[str, Any]:
    if direction not in {"both", "incoming", "outgoing"}:
        raise ValueError("direction must be both, incoming, or outgoing")
    wanted = set(edge_types or [])
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    inc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for edge in load_edges(vault_root, include_projected=True):
        etype = str(edge.get("type", ""))
        if wanted and etype not in wanted:
            continue
        src, dst = str(edge.get("from", "")), str(edge.get("to", ""))
        out[src].append({"id": dst, "edge": etype, "direction": "outgoing", "evidence": edge.get("evidence", "")})
        inc[dst].append({"id": src, "edge": etype, "direction": "incoming", "evidence": edge.get("evidence", "")})
        if edge.get("symmetric") is True or etype in SYMMETRIC_EDGE_TYPES:
            out[dst].append({"id": src, "edge": etype, "direction": "symmetric", "evidence": edge.get("evidence", "")})
            inc[src].append({"id": dst, "edge": etype, "direction": "symmetric", "evidence": edge.get("evidence", "")})

    seen = {node_id}
    queue: deque[tuple[str, int]] = deque([(node_id, 0)])
    nodes: list[dict[str, Any]] = []
    while queue:
        current, level = queue.popleft()
        if level >= depth:
            continue
        candidates: list[dict[str, Any]] = []
        if direction in {"both", "outgoing"}:
            candidates.extend(out.get(current, []))
        if direction in {"both", "incoming"}:
            candidates.extend(inc.get(current, []))
        for candidate in candidates:
            if candidate["id"] in seen:
                continue
            seen.add(candidate["id"])
            nodes.append(candidate)
            queue.append((candidate["id"], level + 1))
    return {"center": node_id, "depth": depth, "nodes": nodes}


def _clean_target(value: Any) -> str | None:
    if isinstance(value, dict):
        value = value.get("slug") or value.get("id") or value.get("title")
    if not isinstance(value, str):
        return None
    text = value.strip()
    while text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()
    if "/" in text:
        text = text.split("/", 1)[-1]
    return validate_slug(text) if text else None


def graph_rebuild_projected(vault_root: str | Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for path in iter_entity_files(vault_root):
        frontmatter, _ = read_markdown(path)
        source_id = frontmatter.get("id") or id_for_path(vault_root, path)
        for field, target_type in ENTITY_FIELD_TO_TYPE.items():
            edge_type = FIELD_TO_EDGE_TYPE[field]
            values = frontmatter.get(field)
            if not values:
                continue
            if isinstance(values, str):
                values = [values]
            if not isinstance(values, list):
                continue
            for value in values:
                slug = _clean_target(value)
                if not slug:
                    continue
                rows.append({
                    "from": source_id,
                    "to": f"{target_type}/{slug}",
                    "type": edge_type,
                    "source": "frontmatter",
                    "field": field,
                })

    out_path = _projected_path(vault_root)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    unique: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows:
        unique[_edge_key(row)] = row
    serialized = "\n".join(json.dumps(row, ensure_ascii=False) for row in unique.values())
    out_path.write_text(serialized + ("\n" if serialized else ""), encoding="utf-8")
    return {"status": "ok", "path": str(out_path), "count": len(unique)}


def graph_stats(vault_root: str | Path) -> dict[str, Any]:
    manual = _load_jsonl(_edge_path(vault_root))
    projected = _load_jsonl(_projected_path(vault_root))
    nodes = {id_for_path(vault_root, path) for path in iter_entity_files(vault_root)}
    for edge in manual + projected:
        if edge.get("from"):
            nodes.add(str(edge["from"]))
        if edge.get("to"):
            nodes.add(str(edge["to"]))
    return {"nodes": len(nodes), "manual_edges": len(manual), "projected_edges": len(projected), "edges": len(manual) + len(projected)}
