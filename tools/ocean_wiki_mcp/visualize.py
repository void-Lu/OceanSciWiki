from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .config import ENTITY_DIRS
from .frontmatter import read_markdown
from .graph import edge_query, load_edges
from .vault import find_entity_path, id_for_path, iter_entity_files

ENTITY_COLORS = {
    "paper": 0x4C78A8,
    "dataset": 0x72B7B2,
    "concept": 0xB279A2,
    "region": 0xF58518,
    "variable": 0x54A24B,
    "method": 0xE45756,
    "instrument": 0xEECA3B,
    "species": 0xFF9DA6,
    "project": 0x9D755D,
    "review": 0xBAB0AC,
    "generated": 0x79706E,
}

CANVAS_COLOR_INDEX = {
    "paper": "4",
    "dataset": "5",
    "concept": "6",
    "region": "3",
    "variable": "2",
    "method": "1",
    "instrument": "2",
    "species": "5",
    "project": "3",
    "review": "1",
    "generated": "0",
}


def _root(vault_root: str | Path) -> Path:
    return Path(vault_root).resolve()


def _entity_type(node_id: str) -> str:
    return node_id.split("/", 1)[0] if "/" in node_id else "generated"


def _node_file(root: Path, node_id: str) -> str:
    try:
        return str(find_entity_path(root, node_id).relative_to(root)).replace("\\", "/")
    except FileNotFoundError:
        return ""


def obsidian_graph_config(vault_root: str | Path) -> dict[str, Any]:
    root = _root(vault_root)
    obsidian_dir = root / ".obsidian"
    obsidian_dir.mkdir(parents=True, exist_ok=True)
    groups = []
    for entity_type, rel_dir in ENTITY_DIRS.items():
        wiki_path = rel_dir.replace("wiki/", "")
        groups.append({"query": f"path:{wiki_path}/", "color": {"a": 1, "rgb": ENTITY_COLORS.get(entity_type, 0x999999)}})
    graph_json = {
        "collapse-filter": True,
        "search": "",
        "showTags": False,
        "showAttachments": False,
        "hideUnresolved": False,
        "showOrphans": True,
        "collapse-color-groups": False,
        "colorGroups": groups,
        "collapse-display": True,
        "showArrow": True,
        "textFadeMultiplier": -2,
        "nodeSizeMultiplier": 1,
        "lineSizeMultiplier": 1,
        "collapse-forces": True,
        "centerStrength": 0.5,
        "repelStrength": 10,
        "linkStrength": 1,
        "linkDistance": 250,
    }
    path = obsidian_dir / "graph.json"
    path.write_text(json.dumps(graph_json, ensure_ascii=False, indent=2), encoding="utf-8")
    app_path = obsidian_dir / "app.json"
    if not app_path.exists():
        app_path.write_text(json.dumps({"showFrontmatter": False, "livePreview": True}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "ok", "path": str(path), "groups": len(groups)}


def _collect_canvas_node_ids(root: Path, focus: str | None, depth: int) -> set[str]:
    if focus:
        neighborhood = edge_query(root, focus, depth=depth)
        return {focus, *(node["id"] for node in neighborhood["nodes"])}
    ids = {id_for_path(root, path) for path in iter_entity_files(root)}
    for edge in load_edges(root, include_projected=True):
        ids.add(str(edge.get("from", "")))
        ids.add(str(edge.get("to", "")))
    return {node for node in ids if node}


def canvas_view_generate(vault_root: str | Path, focus: str | None = None, depth: int = 2) -> dict[str, Any]:
    root = _root(vault_root)
    node_ids = sorted(_collect_canvas_node_ids(root, focus, depth))
    radius = max(300, 90 * len(node_ids))
    nodes = []
    for index, node_id in enumerate(node_ids):
        angle = (2 * math.pi * index / max(1, len(node_ids)))
        kind = _entity_type(node_id)
        file_path = _node_file(root, node_id)
        node = {
            "id": node_id,
            "type": "file" if file_path else "text",
            "x": int(math.cos(angle) * radius),
            "y": int(math.sin(angle) * radius),
            "width": 360,
            "height": 220,
            "color": CANVAS_COLOR_INDEX.get(kind, "0"),
        }
        if file_path:
            node["file"] = file_path
        else:
            node["text"] = node_id
        nodes.append(node)

    node_set = set(node_ids)
    edges = []
    seen = set()
    for index, edge in enumerate(load_edges(root, include_projected=True)):
        src = str(edge.get("from", ""))
        dst = str(edge.get("to", ""))
        etype = str(edge.get("type", ""))
        key = (src, dst, etype)
        if src not in node_set or dst not in node_set or key in seen:
            continue
        seen.add(key)
        edges.append({"id": f"edge-{len(edges)}", "fromNode": src, "toNode": dst, "fromSide": "right", "toSide": "left", "label": etype})

    canvas = {"nodes": nodes, "edges": edges}
    out_dir = root / "wiki" / "11_Generated" / "KnowledgeGraph" / "canvases"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"focus-{focus.replace('/', '-')}.canvas" if focus else "knowledge-map.canvas"
    path = out_dir / name
    path.write_text(json.dumps(canvas, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "ok", "path": str(path), "nodes": len(nodes), "edges": len(edges)}


def visualization_recommendations() -> dict[str, Any]:
    return {
        "plugins": ["Graph Analysis", "Dataview", "Excalidraw"],
        "notes": [
            "Graph Analysis: pathfinding, centrality, isolated cluster detection.",
            "Dataview: query schema-compliant YAML frontmatter.",
            "Excalidraw: annotate Canvas views manually.",
        ],
    }
