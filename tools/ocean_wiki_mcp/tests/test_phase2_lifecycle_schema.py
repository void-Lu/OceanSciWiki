from pathlib import Path

from ocean_wiki_mcp.frontmatter import read_markdown
from ocean_wiki_mcp.graph import load_edges
from ocean_wiki_mcp.lifecycle import (
    experiment_create,
    experiment_design_create,
    experiment_result_record,
    idea_create,
    paper_ingest_scaffold,
    prepare_paper_source,
    report_create,
    review_artifact_create,
)
from ocean_wiki_mcp.linting import vault_lint
from ocean_wiki_mcp.vault import schema_get


def make_schema_vault(tmp_path: Path) -> Path:
    root = tmp_path / "research"
    schema_dir = root / "wiki" / "99_Templates" / "Schemas"
    schema_dir.mkdir(parents=True)
    schema_dir.joinpath("ocean-note.schema.json").write_text(
        """
{
  "required": ["type", "title"],
  "properties": {
    "type": {"enum": ["paper", "dataset", "concept", "method", "region", "variable", "species", "instrument", "project", "review", "generated"]},
    "status": {"enum": ["unread", "skimming", "summarized", "reviewed", "evergreen", "seed", "active", "draft", "stable", "archived", "dropped"]}
  },
  "allOf": [{
    "if": {"properties": {"type": {"const": "paper"}}, "required": ["type"]},
    "then": {"required": ["type", "title", "doi", "year", "domain", "topic", "ocean_basin", "sea_region", "depth_range_m", "study_period", "data_type", "variables"]}
  }]
}
""".strip(),
        encoding="utf-8",
    )
    return root


def assert_schema_type(root: Path, path: str, expected_type: str) -> dict:
    frontmatter, _ = read_markdown(Path(path))
    assert frontmatter["type"] == expected_type
    assert frontmatter["type"] in schema_get(root)["entity_types"]
    return frontmatter


def test_phase2_creation_tools_preserve_existing_schema_types(tmp_path):
    root = make_schema_vault(tmp_path)

    idea = idea_create(root, "Eddy Driven Carbon Export", hypothesis="Mesoscale eddies enhance export.")
    exp = experiment_create(root, "Eddy Carbon Export Sensitivity", linked_idea=idea["id"])
    design = experiment_design_create(root, idea["id"], blocks=[{"name": "main", "metrics": ["export_flux"]}])
    result = experiment_result_record(root, exp["id"], outcome="succeeded", result_summary="Export increased in eddy cores.")
    review = review_artifact_create(root, "Review Eddy Idea", target_id=idea["id"], scores={"novelty": 4}, review_body="Promising but needs regional validation.")
    report = report_create(root, "Pipeline Report", kind="pipeline_report", body="# Pipeline Report\n")

    idea_fm = assert_schema_type(root, idea["path"], "project")
    exp_fm = assert_schema_type(root, exp["path"], "project")
    design_fm = assert_schema_type(root, design["path"], "generated")
    review_fm = assert_schema_type(root, review["path"], "review")
    report_fm = assert_schema_type(root, report["path"], "generated")

    assert idea_fm["kind"] == "idea"
    assert exp_fm["kind"] == "experiment"
    assert exp_fm["linked_idea"] == idea["id"]
    assert result["frontmatter"]["outcome"] == "succeeded"
    assert design_fm["kind"] == "experiment_design"
    assert review_fm["kind"] == "artifact_review"
    assert report_fm["kind"] == "pipeline_report"

    edges = load_edges(root, include_projected=False)
    assert any(edge["from"] == idea["id"] and edge["to"] == exp["id"] and edge["type"] == "tested_by" for edge in edges)

    lint = vault_lint(root)
    assert lint["red"] == 0


def test_paper_scaffold_satisfies_current_paper_required_fields(tmp_path):
    root = make_schema_vault(tmp_path)
    raw = root / "raw" / "00_Inbox" / "2026" / "paper.tex"
    raw.parent.mkdir(parents=True)
    raw.write_text("\\title{Marine Heatwaves and Oxygen}\n\\begin{abstract}A test abstract.\\end{abstract}", encoding="utf-8")

    prepared = prepare_paper_source(root, str(raw), title="Marine Heatwaves and Oxygen", arxiv_id="2606.05140")
    paper = paper_ingest_scaffold(root, "Marine Heatwaves and Oxygen", source_path=prepared["canonical_ingest_path"], fields={"year": 2026})

    frontmatter = assert_schema_type(root, paper["path"], "paper")
    for required in ["doi", "year", "domain", "topic", "ocean_basin", "sea_region", "depth_range_m", "study_period", "data_type", "variables"]:
        assert required in frontmatter
    assert frontmatter["year"] == 2026
    assert frontmatter["domain"] == ""
    assert frontmatter["raw_files"] == [prepared["canonical_ingest_path"]]

    lint = vault_lint(root)
    assert lint["red"] == 0


def test_lint_reports_paper_conditional_required_fields(tmp_path):
    root = make_schema_vault(tmp_path)
    paper_dir = root / "wiki" / "01_Papers" / "2026"
    paper_dir.mkdir(parents=True)
    paper_dir.joinpath("incomplete-paper.md").write_text(
        "---\ntype: paper\ntitle: Incomplete Paper\n---\n\n# Incomplete Paper\n",
        encoding="utf-8",
    )

    lint = vault_lint(root)

    missing = {issue["message"] for issue in lint["issues"] if issue["category"] == "missing-field"}
    assert "Missing required field: variables" in missing
    assert "Missing required field: ocean_basin" in missing


def test_lint_allows_non_ocean_reference_papers_to_omit_ocean_fields(tmp_path):
    root = make_schema_vault(tmp_path)
    paper_dir = root / "wiki" / "01_Papers" / "2026"
    paper_dir.mkdir(parents=True)
    paper_dir.joinpath("attention-is-all-you-need.md").write_text(
        "---\n"
        "type: paper\n"
        "title: Attention Is All You Need\n"
        "doi: null\n"
        "year: 2017\n"
        "ocean_relevance: false\n"
        "---\n\n"
        "# Attention Is All You Need\n",
        encoding="utf-8",
    )

    lint = vault_lint(root)

    paper_issues = [issue for issue in lint["issues"] if issue["file"].endswith("attention-is-all-you-need.md")]
    assert paper_issues == []


def test_paper_scaffold_does_not_force_ocean_fields_for_non_ocean_references(tmp_path):
    root = make_schema_vault(tmp_path)

    paper = paper_ingest_scaffold(
        root,
        "Attention Is All You Need",
        fields={"year": 2017, "doi": None, "ocean_relevance": False},
    )

    frontmatter, _ = read_markdown(Path(paper["path"]))
    assert frontmatter["ocean_relevance"] is False
    assert frontmatter["year"] == 2017
    assert "ocean_basin" not in frontmatter
    assert "sea_region" not in frontmatter
    assert "variables" not in frontmatter

    lint = vault_lint(root)
    paper_issues = [issue for issue in lint["issues"] if issue["file"].endswith("attention-is-all-you-need.md")]
    assert paper_issues == []
