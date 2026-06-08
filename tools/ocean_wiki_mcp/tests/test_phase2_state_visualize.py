from pathlib import Path

from ocean_wiki_mcp.lifecycle import (
    log_operation,
    open_questions_rebuild,
    pipeline_progress_save,
    query_graph_nl,
    session_llm_handoff,
    wiki_maturity_assess,
)
from ocean_wiki_mcp.visualize import canvas_view_generate, obsidian_graph_config, visualization_recommendations
from ocean_wiki_mcp.vault import EntityType, create_entity
from ocean_wiki_mcp.graph import edge_add, graph_rebuild_projected
from ocean_wiki_mcp.server import TOOL_FUNCTIONS


def make_vault(tmp_path: Path) -> Path:
    root = tmp_path / "research"
    create_entity(root, EntityType.PAPER, "Carbon Export Gaps", fields={"year": 2026}, body="# Carbon Export Gaps\n\n## Open Questions\n\n- How do eddies change export seasonality?\n")
    create_entity(root, EntityType.DATASET, "Argo", fields={"summary": "Profiling floats"})
    create_entity(root, EntityType.PROJECT, "Eddy Export Idea", fields={"kind": "idea", "hypothesis": "Eddies enhance export."})
    return root


def test_phase2_state_tools_write_generated_artifacts(tmp_path):
    root = make_vault(tmp_path)

    maturity = wiki_maturity_assess(root)
    assert maturity["level"] in {"cold", "warm", "hot"}
    assert maturity["ideas"] == 1

    gaps = open_questions_rebuild(root)
    assert gaps["count"] == 1
    assert Path(gaps["path"]).read_text(encoding="utf-8").count("export seasonality") == 1

    log = log_operation(root, "phase2 smoke", category="test")
    assert Path(log["path"]).exists()

    progress = pipeline_progress_save(root, "stage1", "completed", details={"notes": "ok"})
    assert Path(progress["markdown_path"]).exists()
    assert Path(progress["json_path"]).exists()

    handoff = session_llm_handoff(root, "review", target_id="project/eddy-export-idea", purpose="review")
    assert handoff["external_llm"] is False
    assert "当前会话内模型" in handoff["instructions"]

    nl = query_graph_nl(root, "What connects Argo and eddies?", max_chars=2000)
    assert nl["external_llm"] is False
    assert "question" in nl


def test_visualization_tools_generate_obsidian_and_canvas_without_schema_changes(tmp_path):
    root = make_vault(tmp_path)
    edge_add(root, "project/eddy-export-idea", "dataset/argo", "related_to")
    graph_rebuild_projected(root)

    graph_config = obsidian_graph_config(root)
    assert Path(graph_config["path"]).name == "graph.json"
    assert graph_config["groups"] >= 1

    canvas = canvas_view_generate(root, focus="project/eddy-export-idea", depth=1)
    canvas_path = Path(canvas["path"])
    assert canvas_path.suffix == ".canvas"
    assert canvas["nodes"] >= 1

    recommendations = visualization_recommendations()
    assert "Graph Analysis" in recommendations["plugins"]


def test_server_exposes_phase2_tool_functions():
    expected = {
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
    }
    assert expected.issubset(TOOL_FUNCTIONS)
