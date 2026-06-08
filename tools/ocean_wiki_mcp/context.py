from __future__ import annotations

from pathlib import Path
from typing import Any

from .graph import graph_stats
from .vault import entity_find, knowledge_graph_dir, vault_stats

PURPOSE_HINTS = {
    "general": "General research context",
    "paper_ingest": "Context for paper ingestion and entity linking",
    "review": "Context for review or synthesis",
    "project": "Context for project planning",
    "graph_exploration": "Context for graph exploration",
}


def context_compile(
    vault_root: str | Path,
    topic_or_entity: str | None = None,
    purpose: str = "general",
    max_chars: int = 8000,
) -> dict[str, Any]:
    stats = vault_stats(vault_root)
    gstats = graph_stats(vault_root)
    title = PURPOSE_HINTS.get(purpose, PURPOSE_HINTS["general"])
    lines = [
        f"# Ocean Wiki Context ({purpose})",
        "",
        f"_Purpose: {title}._",
        "",
        "## Vault Snapshot",
        f"- Raw inbox files: {stats['raw_inbox_files']}",
        f"- Manual edges: {stats['manual_edges']}",
        f"- Projected edges: {stats['projected_edges']}",
        f"- Graph nodes: {gstats['nodes']}",
        "",
        "## Entity Counts",
    ]
    for entity_type, count in stats["entities"].items():
        if count:
            lines.append(f"- {entity_type}: {count}")

    if topic_or_entity:
        matches = entity_find(vault_root, query=topic_or_entity, limit=10)
    else:
        matches = entity_find(vault_root, limit=15)

    if matches:
        lines.extend(["", "## Relevant Entities"])
        for item in matches:
            summary = item.get("summary") or ""
            title_text = item.get("title") or item.get("id")
            line = f"- {item['id']}: {title_text}"
            if summary:
                line += f" — {summary}"
            lines.append(line)

    content = "\n".join(lines).strip() + "\n"
    if len(content) > max_chars:
        content = content[: max(0, max_chars - 20)].rstrip() + "\n...(truncated)\n"

    path = knowledge_graph_dir(vault_root) / "context_brief.md"
    path.write_text(content, encoding="utf-8")
    return {"status": "ok", "purpose": purpose, "path": str(path), "chars": len(content), "content": content}
