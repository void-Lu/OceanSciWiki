from pathlib import Path

from ocean_wiki_mcp.graph import edge_add, edge_query, graph_rebuild_projected, graph_stats
from ocean_wiki_mcp.linting import vault_lint
from ocean_wiki_mcp.context import context_compile
from ocean_wiki_mcp.server import TOOL_FUNCTIONS
from ocean_wiki_mcp.vault import EntityType, create_entity


def make_graph_vault(tmp_path: Path) -> Path:
    root = tmp_path / "research"
    create_entity(root, EntityType.PAPER, "Argo Observes Kuroshio", fields={"year": 2026, "datasets": ["argo"], "regions": ["kuroshio"], "variables": ["temperature"]})
    create_entity(root, EntityType.DATASET, "Argo", fields={"summary": "Profiling floats"})
    create_entity(root, EntityType.REGION, "Kuroshio", fields={"summary": "Western boundary current"})
    create_entity(root, EntityType.VARIABLE, "Temperature", fields={"summary": "Ocean thermal state"})
    return root


def test_edge_add_is_idempotent_and_query_traverses_neighbors(tmp_path):
    root = make_graph_vault(tmp_path)

    first = edge_add(root, "paper/argo-observes-kuroshio", "dataset/argo", "uses_dataset", evidence="methods section", confidence="high")
    second = edge_add(root, "paper/argo-observes-kuroshio", "dataset/argo", "uses_dataset", evidence="duplicate")
    edge_add(root, "dataset/argo", "region/kuroshio", "related_to", evidence="commonly used together")

    assert first["status"] == "ok"
    assert second["status"] == "exists"

    neighborhood = edge_query(root, "paper/argo-observes-kuroshio", depth=1)
    assert {node["id"] for node in neighborhood["nodes"]} == {"dataset/argo"}

    multi_hop = edge_query(root, "paper/argo-observes-kuroshio", depth=2)
    assert {node["id"] for node in multi_hop["nodes"]} == {"dataset/argo", "region/kuroshio"}

    symmetric = edge_query(root, "region/kuroshio", depth=1)
    assert {node["id"] for node in symmetric["nodes"]} == {"dataset/argo"}


def test_projected_edges_graph_stats_lint_and_context(tmp_path):
    root = make_graph_vault(tmp_path)

    projection = graph_rebuild_projected(root)
    assert projection["count"] == 3

    stats = graph_stats(root)
    assert stats["projected_edges"] == 3
    assert stats["nodes"] >= 4

    lint_result = vault_lint(root)
    assert lint_result["red"] == 0
    assert Path(lint_result["report_path"]).exists()

    context = context_compile(root, topic_or_entity="Argo", purpose="paper_ingest", max_chars=1200)
    assert "Argo" in context["content"]
    assert Path(context["path"]).exists()


def test_server_exposes_expected_tool_functions():
    expected = {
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
    }
    assert expected.issubset(TOOL_FUNCTIONS)
