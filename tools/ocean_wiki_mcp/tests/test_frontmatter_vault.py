import json
from pathlib import Path

import pytest

from ocean_wiki_mcp.frontmatter import dumps_frontmatter, loads_markdown
from ocean_wiki_mcp.vault import (
    EntityType,
    create_entity,
    entity_find,
    entity_read,
    entity_update,
    schema_get,
    slugify,
    validate_slug,
    vault_stats,
    wikilink_resolve,
)


def make_vault(tmp_path: Path) -> Path:
    root = tmp_path / "research"
    schema_dir = root / "wiki" / "99_Templates" / "Schemas"
    schema_dir.mkdir(parents=True)
    schema_dir.joinpath("ocean-note.schema.json").write_text(
        json.dumps(
            {
                "required": ["id", "title", "type", "status", "created", "updated"],
                "properties": {
                    "type": {"enum": ["paper", "dataset", "concept", "region", "variable", "method", "instrument", "species", "project", "review", "generated"]},
                    "status": {"enum": ["seed", "active", "draft", "review", "stable", "archived", "dropped"]},
                },
            }
        ),
        encoding="utf-8",
    )
    return root


def test_slugify_and_validate_slug_reject_windows_unsafe_names():
    assert slugify("Kuroshio Mixed Layer Depth: Argo/ERA5 Study") == "kuroshio-mixed-layer-depth-argo-era5-study"
    assert validate_slug("argo-era5") == "argo-era5"
    with pytest.raises(ValueError):
        validate_slug("CON")
    with pytest.raises(ValueError):
        validate_slug("bad:name")
    with pytest.raises(ValueError):
        validate_slug("trailing-dot.")


def test_frontmatter_round_trip_preserves_body():
    markdown = dumps_frontmatter(
        {
            "title": "Argo: profile #1",
            "type": "dataset",
            "tags": ["ocean", "float:profile"],
            "links": {"source": "https://example.test/argo#section"},
        },
        "# Argo\n\nBody\n\n---\n\nnot frontmatter",
    )
    meta, body = loads_markdown(markdown)

    assert meta["title"] == "Argo: profile #1"
    assert meta["tags"] == ["ocean", "float:profile"]
    assert meta["links"]["source"].endswith("#section")
    assert body.startswith("# Argo")
    assert "not frontmatter" in body


def test_create_read_update_find_and_resolve_entity(tmp_path):
    root = make_vault(tmp_path)

    created = create_entity(
        root,
        EntityType.DATASET,
        "Argo Float",
        fields={"aliases": ["Argo"], "tags": ["float", "profile"], "summary": "Global profiling float array"},
        body="## Notes\n\nProfiles temperature and salinity.",
    )

    assert created["id"] == "dataset/argo-float"
    assert Path(created["path"]).exists()

    read = entity_read(root, "dataset/argo-float")
    assert read["frontmatter"]["title"] == "Argo Float"
    assert "Profiles temperature" in read["body"]

    update = entity_update(root, "dataset/argo-float", fields={"status": "active"}, append_fields={"tags": ["in-situ"]})
    assert update["status"] == "ok"

    found = entity_find(root, entity_type="dataset", query="float", tags=["in-situ"])
    assert [item["id"] for item in found] == ["dataset/argo-float"]

    resolved = wikilink_resolve(root, "[[Argo]]")
    assert resolved["id"] == "dataset/argo-float"

    stats = vault_stats(root)
    assert stats["entities"]["dataset"] == 1
    assert stats["raw_inbox_files"] == 0

    schema = schema_get(root)
    assert "paper" in schema["entity_types"]
