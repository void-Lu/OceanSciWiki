from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .context import context_compile as _context_compile
from .config import EntityType
from .evidence import citation_enrich_preview as _citation_enrich_preview
from .evidence import discover_shortlist_prepare as _discover_shortlist_prepare
from .evidence import novelty_evidence_packet as _novelty_evidence_packet
from .graph import edge_add as _edge_add
from .graph import edge_query as _edge_query
from .graph import graph_rebuild_projected as _graph_rebuild_projected
from .graph import graph_stats as _graph_stats
from .lifecycle import experiment_create as _experiment_create
from .lifecycle import experiment_design_create as _experiment_design_create
from .lifecycle import experiment_result_record as _experiment_result_record
from .lifecycle import idea_create as _idea_create
from .lifecycle import log_operation as _log_operation
from .lifecycle import open_questions_rebuild as _open_questions_rebuild
from .lifecycle import paper_ingest_scaffold as _paper_ingest_scaffold
from .lifecycle import pipeline_progress_save as _pipeline_progress_save
from .lifecycle import prepare_paper_source as _prepare_paper_source
from .lifecycle import query_graph_nl as _query_graph_nl
from .lifecycle import report_create as _report_create
from .lifecycle import review_artifact_create as _review_artifact_create
from .lifecycle import session_llm_handoff as _session_llm_handoff
from .lifecycle import wiki_maturity_assess as _wiki_maturity_assess
from .linting import vault_lint as _vault_lint
from .vault import create_entity as _entity_create
from .vault import entity_find as _entity_find
from .vault import entity_read as _entity_read
from .vault import entity_update as _entity_update
from .vault import schema_get as _schema_get
from .vault import vault_stats as _vault_stats
from .vault import wikilink_resolve as _wikilink_resolve
from .visualize import canvas_view_generate as _canvas_view_generate
from .visualize import obsidian_graph_config as _obsidian_graph_config
from .visualize import visualization_recommendations as _visualization_recommendations

mcp = FastMCP("ocean-wiki", json_response=True)

TOOL_FUNCTIONS = {
    "vault_stats",
    "vault_lint",
    "schema_get",
    "entity_find",
    "entity_read",
    "entity_create",
    "entity_update",
    "wikilink_resolve",
    "edge_add",
    "edge_query",
    "graph_rebuild_projected",
    "graph_stats",
    "context_compile",
    "prepare_paper_source",
    "paper_ingest_scaffold",
    "idea_create",
    "experiment_create",
    "experiment_design_create",
    "experiment_result_record",
    "review_artifact_create",
    "report_create",
    "session_llm_handoff",
    "query_graph_nl",
    "wiki_maturity_assess",
    "open_questions_rebuild",
    "log_operation",
    "pipeline_progress_save",
    "obsidian_graph_config",
    "canvas_view_generate",
    "visualization_recommendations",
    "discover_shortlist_prepare",
    "novelty_evidence_packet",
    "citation_enrich_preview",
}


def default_root() -> Path:
    return Path(os.environ.get("OCEAN_WIKI_ROOT", os.getcwd())).resolve()


def _root(root: str | None = None) -> Path:
    return Path(root).resolve() if root else default_root()


@mcp.tool()
def vault_stats(root: str | None = None) -> dict[str, Any]:
    """Return entity, raw inbox, and graph counts for the vault."""
    return _vault_stats(_root(root))


@mcp.tool()
def vault_lint(root: str | None = None) -> dict[str, Any]:
    """Lint frontmatter, wikilinks, slugs, and graph edges."""
    return _vault_lint(_root(root))


@mcp.tool()
def schema_get(root: str | None = None) -> dict[str, Any]:
    """Return the Ocean Wiki JSON schema summary."""
    return _schema_get(_root(root))


@mcp.tool()
def entity_find(root: str | None = None, entity_type: str | None = None, query: str | None = None, tags: list[str] | None = None, limit: int = 20) -> list[dict[str, Any]]:
    """Find entities by type, query text, and tags."""
    return _entity_find(_root(root), entity_type=entity_type, query=query, tags=tags, limit=limit)


@mcp.tool()
def entity_read(path_or_id: str, root: str | None = None) -> dict[str, Any]:
    """Read an entity's frontmatter and Markdown body."""
    return _entity_read(_root(root), path_or_id)


@mcp.tool()
def entity_create(type: str, title: str, root: str | None = None, fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    """Create a new entity note from title, type, optional fields, and optional body."""
    return _entity_create(_root(root), EntityType(type), title, fields=fields, body=body)


@mcp.tool()
def entity_update(path_or_id: str, root: str | None = None, fields: dict[str, Any] | None = None, append_fields: dict[str, list[Any]] | None = None) -> dict[str, Any]:
    """Update frontmatter fields or append to list fields for an entity."""
    return _entity_update(_root(root), path_or_id, fields=fields, append_fields=append_fields)


@mcp.tool()
def wikilink_resolve(name: str, root: str | None = None) -> dict[str, Any]:
    """Resolve an Obsidian wikilink, title, alias, or slug to an entity."""
    return _wikilink_resolve(_root(root), name)


@mcp.tool()
def edge_add(from_id: str, to_id: str, type: str, root: str | None = None, evidence: str | None = None, confidence: str | None = None) -> dict[str, Any]:
    """Add a typed graph edge, idempotently."""
    return _edge_add(_root(root), from_id, to_id, type, evidence=evidence, confidence=confidence)


@mcp.tool()
def edge_query(node_id: str, root: str | None = None, depth: int = 1, direction: str = "both", edge_types: list[str] | None = None) -> dict[str, Any]:
    """Traverse graph neighbors from a node."""
    return _edge_query(_root(root), node_id, depth=depth, direction=direction, edge_types=edge_types)


@mcp.tool()
def graph_rebuild_projected(root: str | None = None) -> dict[str, Any]:
    """Rebuild projected graph edges from frontmatter references."""
    return _graph_rebuild_projected(_root(root))


@mcp.tool()
def graph_stats(root: str | None = None) -> dict[str, Any]:
    """Return graph node and edge counts."""
    return _graph_stats(_root(root))


@mcp.tool()
def context_compile(root: str | None = None, topic_or_entity: str | None = None, purpose: str = "general", max_chars: int = 8000) -> dict[str, Any]:
    """Compile a compact LLM context pack from the local wiki."""
    return _context_compile(_root(root), topic_or_entity=topic_or_entity, purpose=purpose, max_chars=max_chars)


@mcp.tool()
def prepare_paper_source(source: str, root: str | None = None, title: str | None = None, arxiv_id: str | None = None) -> dict[str, Any]:
    """Prepare a local paper source manifest without external LLM/API calls."""
    return _prepare_paper_source(_root(root), source, title=title, arxiv_id=arxiv_id)


@mcp.tool()
def paper_ingest_scaffold(title: str, root: str | None = None, fields: dict[str, Any] | None = None, source_path: str | None = None, body: str | None = None) -> dict[str, Any]:
    """Create a schema-compliant paper scaffold note."""
    return _paper_ingest_scaffold(_root(root), title, fields=fields, source_path=source_path, body=body)


@mcp.tool()
def idea_create(title: str, root: str | None = None, hypothesis: str | None = None, fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    """Create an idea as a schema-compliant project note with kind=idea."""
    return _idea_create(_root(root), title, hypothesis=hypothesis, fields=fields, body=body)


@mcp.tool()
def experiment_create(title: str, root: str | None = None, linked_idea: str | None = None, fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    """Create an experiment as a schema-compliant project note with kind=experiment."""
    return _experiment_create(_root(root), title, linked_idea=linked_idea, fields=fields, body=body)


@mcp.tool()
def experiment_design_create(idea_id: str, root: str | None = None, title: str | None = None, blocks: list[dict[str, Any]] | None = None, body: str | None = None) -> dict[str, Any]:
    """Create a generated experiment design document linked to an idea."""
    return _experiment_design_create(_root(root), idea_id, title=title, blocks=blocks, body=body)


@mcp.tool()
def experiment_result_record(experiment_id: str, outcome: str, result_summary: str, root: str | None = None, body: str | None = None) -> dict[str, Any]:
    """Record experiment outcome and update the Results section."""
    return _experiment_result_record(_root(root), experiment_id, outcome=outcome, result_summary=result_summary, body=body)


@mcp.tool()
def review_artifact_create(title: str, root: str | None = None, target_id: str | None = None, rubric: dict[str, Any] | None = None, review_body: str | None = None, scores: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create a schema-compliant review artifact from in-session model output."""
    return _review_artifact_create(_root(root), title, target_id=target_id, rubric=rubric, review_body=review_body, scores=scores)


@mcp.tool()
def report_create(title: str, root: str | None = None, kind: str = "report", fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    """Create a schema-compliant generated report."""
    return _report_create(_root(root), title, kind=kind, fields=fields, body=body)


@mcp.tool()
def session_llm_handoff(task: str, root: str | None = None, target_id: str | None = None, purpose: str = "review", max_chars: int = 8000) -> dict[str, Any]:
    """Return a context handoff for the current chat model; never calls external LLM APIs."""
    return _session_llm_handoff(_root(root), task, target_id=target_id, purpose=purpose, max_chars=max_chars)


@mcp.tool()
def query_graph_nl(question: str, root: str | None = None, max_chars: int = 8000) -> dict[str, Any]:
    """Prepare graph-aware context for an in-session natural-language answer."""
    return _query_graph_nl(_root(root), question, max_chars=max_chars)


@mcp.tool()
def wiki_maturity_assess(root: str | None = None) -> dict[str, Any]:
    """Assess local wiki maturity without external services."""
    return _wiki_maturity_assess(_root(root))


@mcp.tool()
def open_questions_rebuild(root: str | None = None) -> dict[str, Any]:
    """Rebuild generated open questions from schema-compliant notes."""
    return _open_questions_rebuild(_root(root))


@mcp.tool()
def log_operation(message: str, root: str | None = None, category: str = "general") -> dict[str, Any]:
    """Append a generated operation log entry."""
    return _log_operation(_root(root), message, category=category)


@mcp.tool()
def pipeline_progress_save(stage: str, status: str, root: str | None = None, details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Save generated pipeline progress markdown and JSON snapshots."""
    return _pipeline_progress_save(_root(root), stage, status, details=details)


@mcp.tool()
def obsidian_graph_config(root: str | None = None) -> dict[str, Any]:
    """Generate Obsidian graph color config for current schema entity directories."""
    return _obsidian_graph_config(_root(root))


@mcp.tool()
def canvas_view_generate(root: str | None = None, focus: str | None = None, depth: int = 2) -> dict[str, Any]:
    """Generate an Obsidian Canvas view from local graph artifacts."""
    return _canvas_view_generate(_root(root), focus=focus, depth=depth)


@mcp.tool()
def visualization_recommendations() -> dict[str, Any]:
    """Return recommended Obsidian plugins for graph exploration."""
    return _visualization_recommendations()


@mcp.tool()
def discover_shortlist_prepare(root: str | None = None, mode: str = "from_wiki", topic: str | None = None, anchor_ids: list[str] | None = None, candidates: list[dict[str, Any]] | None = None, candidate_file: str | None = None, allow_network: bool = False, network_sources: list[str] | None = None, limit: int = 12, max_chars: int = 12000, apply: bool = False, write_actions: list[str] | None = None, selected: list[str] | None = None, on_conflict: str = "error") -> dict[str, Any]:
    """Prepare a next-reading evidence packet and optional controlled paper ingest."""
    return _discover_shortlist_prepare(_root(root), mode=mode, topic=topic, anchor_ids=anchor_ids, candidates=candidates, candidate_file=candidate_file, allow_network=allow_network, network_sources=network_sources, limit=limit, max_chars=max_chars, apply=apply, write_actions=write_actions, selected=selected, on_conflict=on_conflict)


@mcp.tool()
def novelty_evidence_packet(target: str, root: str | None = None, candidates: list[dict[str, Any]] | None = None, candidate_file: str | None = None, allow_network: bool = False, network_sources: list[str] | None = None, max_chars: int = 12000, apply: bool = False, write_actions: list[str] | None = None, proposed_scores: dict[str, int] | None = None, review_body: str | None = None, on_conflict: str = "error") -> dict[str, Any]:
    """Prepare novelty evidence and optional controlled review/target updates."""
    return _novelty_evidence_packet(target, _root(root), candidates=candidates, candidate_file=candidate_file, allow_network=allow_network, network_sources=network_sources, max_chars=max_chars, apply=apply, write_actions=write_actions, proposed_scores=proposed_scores, review_body=review_body, on_conflict=on_conflict)


@mcp.tool()
def citation_enrich_preview(paper_id: str, root: str | None = None, references: list[dict[str, Any]] | None = None, citations: list[dict[str, Any]] | None = None, evidence_file: str | None = None, allow_network: bool = False, network_sources: list[str] | None = None, max_items: int = 50, apply: bool = False, write_actions: list[str] | None = None, selected_edges: list[str] | None = None, selected_papers: list[str] | None = None, on_conflict: str = "error") -> dict[str, Any]:
    """Preview citation enrichment and optionally persist selected edges."""
    return _citation_enrich_preview(paper_id, _root(root), references=references, citations=citations, evidence_file=evidence_file, allow_network=allow_network, network_sources=network_sources, max_items=max_items, apply=apply, write_actions=write_actions, selected_edges=selected_edges, selected_papers=selected_papers, on_conflict=on_conflict)


def run() -> None:
    mcp.run(transport="stdio")
