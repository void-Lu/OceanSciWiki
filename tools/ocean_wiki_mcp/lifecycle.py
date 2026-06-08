from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .context import context_compile
from .frontmatter import read_markdown, write_markdown
from .graph import edge_add, edge_query, graph_stats
from .vault import create_entity, entity_read, entity_update, find_entity_path, iter_entity_files, knowledge_graph_dir, slugify, validate_slug, vault_stats

PAPER_REQUIRED_DEFAULTS: dict[str, Any] = {
    "doi": None,
    "year": None,
    "domain": "",
    "topic": [],
    "ocean_basin": [],
    "sea_region": [],
    "depth_range_m": [],
    "study_period": None,
    "data_type": [],
    "variables": [],
}
PAPER_BIBLIOGRAPHIC_DEFAULTS: dict[str, Any] = {
    "doi": None,
    "year": None,
}

OUTCOME_TO_STATUS = {
    "succeeded": "stable",
    "partially_supported": "reviewed",
    "not_supported": "dropped",
    "failed": "dropped",
    "inconclusive": "reviewed",
}

QUESTION_HEADINGS = {
    "open questions",
    "open question",
    "open problems",
    "open problem",
    "research questions",
    "research question",
    "gaps",
    "known gaps",
    "methodological gaps",
}


def _root(vault_root: str | Path) -> Path:
    return Path(vault_root).resolve()


def _today() -> str:
    return date.today().isoformat()


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _ensure_inside(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"path escapes vault root: {path}") from exc
    return resolved


def _relative_to_root(root: Path, path: Path) -> str:
    return str(_ensure_inside(root, path).relative_to(root)).replace("\\", "/")


def _resolve_source(root: Path, source: str | Path) -> Path:
    raw = Path(source)
    candidate = raw if raw.is_absolute() else root / raw
    if not candidate.exists():
        raise FileNotFoundError(f"source not found: {source}")
    return _ensure_inside(root, candidate)


def _extract_arxiv_id(text: str) -> str:
    match = re.search(r"(?<!\d)(\d{4}\.\d{4,5})(?:v\d+)?(?!\d)", text)
    return match.group(1) if match else ""


def _guess_title_from_tex(text: str, fallback: str) -> str:
    match = re.search(r"\\(?:[a-zA-Z]*title[a-zA-Z]*)\s*\{(.+?)\}", text, re.DOTALL)
    if not match:
        return fallback
    title = re.sub(r"\s+", " ", match.group(1)).strip()
    title = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", "", title)
    title = title.replace("{", "").replace("}", "")
    return title.strip() or fallback


def _extract_abstract(text: str, limit: int = 1200) -> str:
    match = re.search(r"\\begin\{abstract\}(.+?)\\end\{abstract\}", text, re.DOTALL | re.IGNORECASE)
    if not match:
        return ""
    abstract = re.sub(r"\s+", " ", match.group(1)).strip()
    return abstract[:limit]


def _scan_source(path: Path) -> Path | None:
    if path.is_file():
        return path
    tex = sorted(path.rglob("*.tex"))
    if tex:
        return tex[0]
    pdf = sorted(path.rglob("*.pdf"))
    if pdf:
        return pdf[0]
    md = sorted(path.rglob("*.md"))
    if md:
        return md[0]
    return None


def _append_or_replace_section(body: str, heading: str, content: str) -> str:
    section = f"## {heading}\n\n{content.strip()}\n"
    pattern = re.compile(rf"^## {re.escape(heading)}\s*\n.*?(?=^##\s+|\Z)", re.MULTILINE | re.DOTALL)
    if pattern.search(body):
        return pattern.sub(section, body).rstrip() + "\n"
    return body.rstrip() + "\n\n" + section


def prepare_paper_source(vault_root: str | Path, source: str, title: str | None = None, arxiv_id: str | None = None) -> dict[str, Any]:
    """Prepare a local source manifest without external model/API calls."""
    root = _root(vault_root)
    source_path = _resolve_source(root, source)
    candidate = _scan_source(source_path)
    warnings: list[str] = []
    if candidate is None:
        warnings.append("no .tex, .pdf, or .md file found in source directory")
        candidate = source_path

    text = ""
    if candidate.is_file() and candidate.suffix.lower() in {".tex", ".md", ".txt"}:
        text = candidate.read_text(encoding="utf-8", errors="ignore")[:120000]
    elif candidate.is_file() and candidate.suffix.lower() == ".pdf":
        warnings.append("pdf text extraction is intentionally not performed by MCP; inspect in-session and pass title/arxiv_id when confident")

    fallback_title = candidate.stem.replace("_", " ").replace("-", " ").strip() or "Untitled"
    final_title = (title or "").strip() or (_guess_title_from_tex(text, fallback_title) if text else fallback_title)
    final_arxiv_id = (arxiv_id or "").strip() or _extract_arxiv_id(f"{source_path.name} {candidate.name} {text[:2000]}")
    abstract = _extract_abstract(text)
    canonical = _relative_to_root(root, candidate)

    manifest = {
        "entry_id": f"local:{slugify(_relative_to_root(root, source_path))}",
        "source_kind": "paper",
        "source_path": _relative_to_root(root, source_path),
        "resolved_source_path": _relative_to_root(root, candidate),
        "prepared_path": None,
        "canonical_ingest_path": canonical,
        "original_format": "directory" if source_path.is_dir() else source_path.suffix.lower().lstrip("."),
        "ingest_format": candidate.suffix.lower().lstrip(".") if candidate.is_file() else "directory",
        "title": final_title,
        "abstract_excerpt": abstract,
        "arxiv_id": final_arxiv_id,
        "warnings": warnings,
        "usable": candidate.exists(),
        "external_llm": False,
        "external_network": False,
    }
    out_dir = root / "raw" / "tmp" / "papers"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{slugify(final_title)}.prepare.json"
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["manifest_path"] = _relative_to_root(root, out_path)
    return manifest


def paper_ingest_scaffold(
    vault_root: str | Path,
    title: str,
    fields: dict[str, Any] | None = None,
    source_path: str | None = None,
    body: str | None = None,
) -> dict[str, Any]:
    requested = fields or {}
    non_ocean = requested.get("ocean_relevance") is False or str(requested.get("domain", "")).strip().lower() in {"non-ocean", "non_ocean", "not-ocean", "not_ocean", "general", "other"}
    merged = dict(PAPER_BIBLIOGRAPHIC_DEFAULTS if non_ocean else PAPER_REQUIRED_DEFAULTS)
    merged.update(requested)
    raw_files = list(merged.get("raw_files") or [])
    if source_path and source_path not in raw_files:
        raw_files.append(source_path)
    merged["raw_files"] = raw_files
    content = body or f"# {title}\n\n## Summary\n\n## Key Findings\n\n## Open Questions\n\n"
    return create_entity(vault_root, "paper", title, fields=merged, body=content)


def idea_create(vault_root: str | Path, title: str, hypothesis: str | None = None, fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    merged = {"kind": "idea", "status": "draft", "hypothesis": hypothesis, "hypotheses": [hypothesis] if hypothesis else [], "linked_experiments": []}
    merged.update(fields or {})
    content = body or f"# {title}\n\n## Research Questions\n\n## Hypotheses\n\n{hypothesis or ''}\n\n## Evidence\n\n## Experiments\n\n## Open Questions\n\n"
    return create_entity(vault_root, "project", title, fields=merged, body=content)


def experiment_create(vault_root: str | Path, title: str, linked_idea: str | None = None, fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    merged = {"kind": "experiment", "status": "draft", "linked_idea": linked_idea, "outcome": None, "result_summary": None}
    merged.update(fields or {})
    content = body or f"# {title}\n\n## Design\n\n## Results\n\n## Analysis\n\n## Follow-up\n\n"
    created = create_entity(vault_root, "project", title, fields=merged, body=content)
    if linked_idea:
        edge_add(vault_root, linked_idea, created["id"], "tested_by", evidence="Created by experiment_create", confidence="medium")
        try:
            entity_update(vault_root, linked_idea, append_fields={"linked_experiments": [created["id"]]})
        except FileNotFoundError:
            pass
    return created


def experiment_design_create(vault_root: str | Path, idea_id: str, title: str | None = None, blocks: list[dict[str, Any]] | None = None, body: str | None = None) -> dict[str, Any]:
    design_title = title or f"Experiment Design for {idea_id}"
    block_lines = []
    for block in blocks or []:
        name = block.get("name", "block")
        metrics = ", ".join(str(item) for item in block.get("metrics", []) or [])
        block_lines.append(f"### {name}\n\n- Metrics: {metrics}\n")
    content = body or f"# {design_title}\n\n## Idea Summary\n\nLinked idea: `{idea_id}`\n\n## Experiment Blocks\n\n" + "\n".join(block_lines)
    created = create_entity(vault_root, "generated", design_title, fields={"kind": "experiment_design", "linked_idea": idea_id, "blocks": blocks or []}, body=content)
    edge_add(vault_root, created["id"], idea_id, "plans", evidence="Experiment design targets idea", confidence="medium")
    return created


def experiment_result_record(vault_root: str | Path, experiment_id: str, outcome: str, result_summary: str, body: str | None = None) -> dict[str, Any]:
    path = find_entity_path(vault_root, experiment_id)
    frontmatter, markdown = read_markdown(path)
    frontmatter["outcome"] = outcome
    frontmatter["result_summary"] = result_summary
    frontmatter["status"] = OUTCOME_TO_STATUS.get(outcome, "reviewed")
    frontmatter["updated"] = _today()
    new_body = _append_or_replace_section(markdown, "Results", body or result_summary)
    write_markdown(path, frontmatter, new_body)
    return {"status": "ok", "id": frontmatter.get("id") or experiment_id, "path": str(path), "frontmatter": frontmatter}


def review_artifact_create(
    vault_root: str | Path,
    title: str,
    target_id: str | None = None,
    rubric: dict[str, Any] | None = None,
    review_body: str | None = None,
    scores: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = review_body or f"# {title}\n\n## Rubric\n\n## Findings\n\n## Recommendations\n\n"
    created = create_entity(vault_root, "review", title, fields={"kind": "artifact_review", "target_id": target_id, "rubric": rubric or {}, "scores": scores or {}}, body=body)
    if target_id:
        edge_add(vault_root, created["id"], target_id, "evaluates", evidence="Review artifact target", confidence="medium")
    return created


def report_create(vault_root: str | Path, title: str, kind: str = "report", fields: dict[str, Any] | None = None, body: str | None = None) -> dict[str, Any]:
    merged = {"kind": kind, "status": "draft"}
    merged.update(fields or {})
    return create_entity(vault_root, "generated", title, fields=merged, body=body or f"# {title}\n\n")


def session_llm_handoff(vault_root: str | Path, task: str, target_id: str | None = None, purpose: str = "review", max_chars: int = 8000) -> dict[str, Any]:
    context = context_compile(vault_root, topic_or_entity=target_id, purpose=purpose, max_chars=max_chars)
    return {
        "task": task,
        "target_id": target_id,
        "purpose": purpose,
        "external_llm": False,
        "instructions": "请使用当前会话内模型完成该任务；MCP server 不会调用外部 LLM 或读取 API key。",
        "expected_schema": {"summary": "string", "findings": ["string"], "recommended_tool_calls": ["string"]},
        "context": context["content"],
    }


def query_graph_nl(vault_root: str | Path, question: str, max_chars: int = 8000) -> dict[str, Any]:
    context = context_compile(vault_root, topic_or_entity=question, purpose="graph_exploration", max_chars=max_chars)
    return {
        "question": question,
        "external_llm": False,
        "instructions": "请基于 context 和可用 graph/entity 工具在当前会话内回答；如需更多证据，先调用 edge_query/entity_read。",
        "context": context["content"],
    }


def wiki_maturity_assess(vault_root: str | Path) -> dict[str, Any]:
    stats = vault_stats(vault_root)
    gstats = graph_stats(vault_root)
    projects = list(iter_entity_files(vault_root, "project"))
    ideas = 0
    experiments = 0
    completed = 0
    for path in projects:
        fm, _ = read_markdown(path)
        if fm.get("kind") == "idea":
            ideas += 1
        if fm.get("kind") == "experiment":
            experiments += 1
            if fm.get("outcome") in {"succeeded", "partially_supported"}:
                completed += 1
    papers = stats["entities"].get("paper", 0)
    if papers >= 20 and ideas >= 10 and completed >= 3:
        level = "hot"
    elif papers >= 5 or ideas >= 3 or experiments >= 2:
        level = "warm"
    else:
        level = "cold"
    return {"level": level, "papers": papers, "projects": stats["entities"].get("project", 0), "ideas": ideas, "experiments": experiments, "experiments_completed": completed, "edges": gstats["edges"], "graph_nodes": gstats["nodes"]}


def _extract_question_items(body: str) -> list[str]:
    lines = body.splitlines()
    out: list[str] = []
    active = False
    for line in lines:
        heading = re.match(r"^(#{2,4})\s+(.+?)\s*$", line)
        if heading:
            title = heading.group(2).strip().lower()
            active = title in QUESTION_HEADINGS
            continue
        if active and line.strip().startswith(("- ", "* ")):
            out.append(line.strip()[2:].strip())
    return out


def open_questions_rebuild(vault_root: str | Path) -> dict[str, Any]:
    items: list[str] = []
    for path in iter_entity_files(vault_root):
        fm, body = read_markdown(path)
        source = fm.get("id") or path.stem
        for question in _extract_question_items(body):
            items.append(f"- `{source}`: {question}")
    content = "# Ocean Wiki Open Questions\n\n_Auto-generated from schema-compliant notes. Do not edit manually._\n\n"
    content += "\n".join(items) + "\n" if items else "_No open questions detected yet._\n"
    path = knowledge_graph_dir(vault_root) / "open_questions.md"
    path.write_text(content, encoding="utf-8")
    return {"status": "ok", "path": str(path), "count": len(items)}


def log_operation(vault_root: str | Path, message: str, category: str = "general") -> dict[str, Any]:
    path = knowledge_graph_dir(vault_root) / "operation_log.md"
    if not path.exists():
        path.write_text("# Ocean Wiki Operation Log\n\n", encoding="utf-8")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"## [{_now()}] {category}\n\n{message}\n\n")
    return {"status": "ok", "path": str(path)}


def pipeline_progress_save(vault_root: str | Path, stage: str, status: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {"stage": stage, "status": status, "updated": _now(), "details": details or {}}
    graph_dir = knowledge_graph_dir(vault_root)
    json_path = graph_dir / "pipeline-progress.json"
    md_path = graph_dir / "pipeline-progress.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(
        f"# Pipeline Progress\n\n- Stage: `{stage}`\n- Status: `{status}`\n- Updated: `{payload['updated']}`\n\n## Details\n\n```json\n{json.dumps(payload['details'], ensure_ascii=False, indent=2)}\n```\n",
        encoding="utf-8",
    )
    return {"status": "ok", "markdown_path": str(md_path), "json_path": str(json_path), "payload": payload}
