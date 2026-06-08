from pathlib import Path

from ocean_wiki_mcp.evidence import (
    citation_enrich_preview,
    discover_shortlist_prepare,
    novelty_evidence_packet,
)
from ocean_wiki_mcp.frontmatter import read_markdown
from ocean_wiki_mcp.graph import load_edges
from ocean_wiki_mcp.lifecycle import idea_create, paper_ingest_scaffold
from ocean_wiki_mcp.server import TOOL_FUNCTIONS
from ocean_wiki_mcp.vault import EntityType, create_entity, entity_find, entity_read


def make_vault(tmp_path: Path) -> Path:
    root = tmp_path / "research"
    paper_ingest_scaffold(
        root,
        "Carbon Export Gaps",
        fields={"year": 2026, "topic": ["carbon export"], "arxiv_id": "2606.00001"},
        body="# Carbon Export Gaps\n\n## Open Questions\n\n- How do eddies change export seasonality?\n",
    )
    create_entity(root, EntityType.METHOD, "Eddy Tracking", fields={"summary": "Detects mesoscale eddies"})
    idea_create(root, "Eddy Export Idea", hypothesis="Eddies enhance carbon export.")
    return root


def test_phase3_tools_are_registered():
    expected = {
        "discover_shortlist_prepare",
        "novelty_evidence_packet",
        "citation_enrich_preview",
    }
    assert expected.issubset(TOOL_FUNCTIONS)


def test_discover_shortlist_plans_ingest_without_writing_when_apply_false(tmp_path):
    root = make_vault(tmp_path)
    candidate = {
        "title": "Eddy Carbon Export Seasonality",
        "arxiv_id": "2606.99999",
        "year": 2026,
        "abstract": "Mesoscale eddies alter carbon export seasonality.",
        "source": "manual",
    }

    result = discover_shortlist_prepare(
        root,
        mode="from_candidates",
        candidates=[candidate],
        apply=False,
        write_actions=["ingest_papers"],
        selected=["arxiv:2606.99999"],
    )

    assert result["external_network"] is False
    assert result["writes_enabled"] is False
    assert result["applied_writes"] == []
    assert result["planned_writes"][0]["action"] == "ingest_papers"
    assert result["shortlist"][0]["known_status"] == "new"
    assert entity_find(root, entity_type="paper", query="Eddy Carbon Export Seasonality") == []


def test_discover_shortlist_ingests_only_selected_candidates(tmp_path):
    root = make_vault(tmp_path)
    candidates = [
        {"title": "Selected Carbon Export Paper", "arxiv_id": "2606.11111", "year": 2026, "abstract": "carbon export", "source": "manual"},
        {"title": "Ignored Carbon Export Paper", "arxiv_id": "2606.22222", "year": 2026, "abstract": "carbon export", "source": "manual"},
    ]

    result = discover_shortlist_prepare(
        root,
        mode="from_candidates",
        candidates=candidates,
        apply=True,
        write_actions=["ingest_papers"],
        selected=["arxiv:2606.11111"],
    )

    assert result["writes_enabled"] is True
    assert [write["action"] for write in result["applied_writes"]] == ["ingest_papers"]
    assert entity_find(root, entity_type="paper", query="Selected Carbon Export Paper")
    assert entity_find(root, entity_type="paper", query="Ignored Carbon Export Paper") == []


def test_discover_ingest_preserves_non_ocean_reference_marker(tmp_path):
    root = make_vault(tmp_path)

    result = discover_shortlist_prepare(
        root,
        mode="from_candidates",
        candidates=[{
            "title": "Attention Is All You Need",
            "arxiv_id": "1706.03762",
            "year": 2017,
            "source": "manual",
            "ocean_relevance": False,
        }],
        apply=True,
        write_actions=["ingest_papers"],
        selected=["arxiv:1706.03762"],
    )

    assert result["conflicts"] == []
    paper = entity_read(root, "paper/attention-all-you-need")
    assert paper["frontmatter"]["ocean_relevance"] is False
    assert "ocean_basin" not in paper["frontmatter"]
    assert "variables" not in paper["frontmatter"]


def test_discover_shortlist_uses_mocked_network_candidates(tmp_path, monkeypatch):
    root = make_vault(tmp_path)

    def fake_fetch(query, sources, limit):
        assert query == "eddy carbon export"
        assert sources == ["arxiv"]
        return [
            {
                "title": "Network Eddy Paper",
                "arxiv_id": "2606.33333",
                "year": 2026,
                "abstract": "eddy carbon export",
                "source": "arxiv",
            }
        ], []

    monkeypatch.setattr("ocean_wiki_mcp.evidence.fetch_external_candidates", fake_fetch)

    result = discover_shortlist_prepare(root, mode="from_topic", topic="eddy carbon export", allow_network=True, network_sources=["arxiv"])

    assert result["external_network"] is True
    assert result["degraded_sources"] == []
    assert result["shortlist"][0]["title"] == "Network Eddy Paper"


def test_novelty_packet_can_create_review_and_update_target_without_overwriting_conflicts(tmp_path):
    root = make_vault(tmp_path)

    result = novelty_evidence_packet(
        "project/eddy-export-idea",
        root,
        candidates=[{"title": "Prior Eddy Export", "abstract": "eddies enhance carbon export", "source": "manual"}],
        apply=True,
        write_actions=["create_review", "update_target"],
        proposed_scores={"novelty_score": 4},
        review_body="Evidence suggests moderate novelty.",
    )

    assert result["writes_enabled"] is True
    assert {write["action"] for write in result["applied_writes"]} == {"create_review", "update_target"}
    updated = entity_read(root, "project/eddy-export-idea")
    assert updated["frontmatter"]["novelty_score"] == 4
    assert entity_find(root, entity_type="review", query="Novelty Review")

    conflict = novelty_evidence_packet(
        "project/eddy-export-idea",
        root,
        apply=True,
        write_actions=["update_target"],
        proposed_scores={"novelty_score": 5},
        on_conflict="error",
    )

    assert conflict["conflicts"]
    reread = entity_read(root, "project/eddy-export-idea")
    assert reread["frontmatter"]["novelty_score"] == 4


def test_citation_preview_applies_only_selected_edges_idempotently(tmp_path):
    root = make_vault(tmp_path)
    source = paper_ingest_scaffold(root, "Citing Paper", fields={"year": 2026, "arxiv_id": "2606.44444"})
    target = paper_ingest_scaffold(root, "Referenced Paper", fields={"year": 2025, "arxiv_id": "2501.12345"})

    preview = citation_enrich_preview(
        source["id"],
        root,
        references=[{"title": "Referenced Paper", "arxiv_id": "2501.12345", "source": "manual"}],
        apply=False,
    )

    assert preview["edge_preview"][0]["type"] == "cites"
    assert load_edges(root, include_projected=False) == []

    applied = citation_enrich_preview(
        source["id"],
        root,
        references=[{"title": "Referenced Paper", "arxiv_id": "2501.12345", "source": "manual"}],
        apply=True,
        write_actions=["apply_edges"],
        selected_edges=[preview["edge_preview"][0]["edge_id"]],
    )
    repeated = citation_enrich_preview(
        source["id"],
        root,
        references=[{"title": "Referenced Paper", "arxiv_id": "2501.12345", "source": "manual"}],
        apply=True,
        write_actions=["apply_edges"],
        selected_edges=[preview["edge_preview"][0]["edge_id"]],
    )

    edges = load_edges(root, include_projected=False)
    assert len(edges) == 1
    assert edges[0]["from"] == source["id"]
    assert edges[0]["to"] == target["id"]
    assert edges[0]["type"] == "cites"
    assert applied["applied_writes"][0]["action"] == "apply_edges"
    assert repeated["applied_writes"] == []
    assert repeated["planned_writes"][0]["would_be_duplicate"] is True
