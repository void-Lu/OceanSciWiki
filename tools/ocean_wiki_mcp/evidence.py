from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any

from .frontmatter import read_markdown
from .graph import edge_add, load_edges
from .lifecycle import paper_ingest_scaffold, review_artifact_create
from .vault import entity_find, entity_read, entity_update, iter_entity_files, knowledge_graph_dir, slugify

ALLOWED_CONFLICT_POLICIES = {"error", "append", "merge", "new_version"}
ALLOWED_WRITE_ACTIONS = {"save_packet", "ingest_papers", "create_review", "update_target", "apply_edges"}
MAX_LIMIT = 50
MAX_CHARS = 50000


def _root(vault_root: str | Path) -> Path:
    return Path(vault_root).resolve()


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _audit(allow_network: bool, apply: bool) -> dict[str, Any]:
    return {
        "external_network": bool(allow_network),
        "writes_enabled": bool(apply),
        "planned_writes": [],
        "applied_writes": [],
        "conflicts": [],
        "degraded_sources": [],
    }


def _validate_options(on_conflict: str, write_actions: list[str] | None) -> list[str]:
    if on_conflict not in ALLOWED_CONFLICT_POLICIES:
        raise ValueError(f"unknown conflict policy: {on_conflict}")
    actions = [str(action) for action in (write_actions or [])]
    unknown = [action for action in actions if action not in ALLOWED_WRITE_ACTIONS]
    if unknown:
        raise ValueError(f"unknown write actions: {unknown}")
    return actions


def _ensure_inside(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"path escapes vault root: {path}") from exc
    return resolved


def _load_json_file(root: Path, file_path: str | None) -> Any:
    if not file_path:
        return None
    path = Path(file_path)
    resolved = _ensure_inside(root, path if path.is_absolute() else root / path)
    return json.loads(resolved.read_text(encoding="utf-8"))


def _items_from_file(root: Path, file_path: str | None, keys: tuple[str, ...] = ("candidates",)) -> list[dict[str, Any]]:
    data = _load_json_file(root, file_path)
    if data is None:
        return []
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    raise ValueError("JSON file must contain a list or a supported list field")


def _clean_arxiv_id(value: Any) -> str:
    text = str(value or "").strip()
    text = re.sub(r"(?i)^arxiv:", "", text)
    match = re.search(r"(?<!\d)(\d{4}\.\d{4,5})(?:v\d+)?(?!\d)", text)
    return match.group(1) if match else ""


def _clean_doi(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text)
    return text


def _norm_title(value: Any) -> str:
    text = str(value or "").lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokenize(value: Any) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", str(value or "").lower()) if len(token) > 2}


def _candidate_id(candidate: dict[str, Any]) -> str:
    arxiv_id = _clean_arxiv_id(candidate.get("arxiv_id") or candidate.get("arxiv"))
    if arxiv_id:
        return f"arxiv:{arxiv_id}"
    doi = _clean_doi(candidate.get("doi"))
    if doi:
        return f"doi:{doi}"
    provider_id = candidate.get("paperId") or candidate.get("openalex_id") or candidate.get("provider_id")
    if provider_id:
        return f"provider:{provider_id}"
    title = str(candidate.get("title") or "untitled")
    return f"title:{slugify(title)}"


def _normalize_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    item = dict(candidate)
    item["title"] = str(item.get("title") or "Untitled").strip() or "Untitled"
    item["arxiv_id"] = _clean_arxiv_id(item.get("arxiv_id") or item.get("arxiv"))
    item["doi"] = _clean_doi(item.get("doi"))
    item["source"] = str(item.get("source") or "manual")
    item["candidate_id"] = _candidate_id(item)
    return item


def _paper_index(root: Path) -> list[dict[str, Any]]:
    papers: list[dict[str, Any]] = []
    for path in iter_entity_files(root, "paper"):
        fm, body = read_markdown(path)
        arxiv = _clean_arxiv_id(fm.get("arxiv_id") or fm.get("arxiv"))
        papers.append({
            "id": fm.get("id") or f"paper/{path.stem}",
            "path": str(path),
            "title": fm.get("title") or path.stem,
            "title_norm": _norm_title(fm.get("title") or path.stem),
            "arxiv_id": arxiv,
            "doi": _clean_doi(fm.get("doi")),
            "body": body,
            "frontmatter": fm,
        })
    return papers


def _match_paper(root: Path, candidate: dict[str, Any]) -> dict[str, Any] | None:
    title_norm = _norm_title(candidate.get("title"))
    arxiv = _clean_arxiv_id(candidate.get("arxiv_id"))
    doi = _clean_doi(candidate.get("doi"))
    for paper in _paper_index(root):
        if doi and paper["doi"] == doi:
            return {**paper, "match": "doi"}
        if arxiv and paper["arxiv_id"] == arxiv:
            return {**paper, "match": "arxiv_id"}
        if title_norm and paper["title_norm"] == title_norm:
            return {**paper, "match": "title"}
    return None


def _known_status(root: Path, candidate: dict[str, Any]) -> str:
    match = _match_paper(root, candidate)
    if not match:
        return "new"
    if match["match"] in {"doi", "arxiv_id"}:
        return "known"
    return "possible_duplicate"


def _profile(root: Path, topic: str | None = None, anchor_ids: list[str] | None = None) -> dict[str, Any]:
    topics: set[str] = set(_tokenize(topic))
    methods: set[str] = set()
    open_questions: list[str] = []
    for path in iter_entity_files(root):
        fm, body = read_markdown(path)
        if fm.get("type") in {"paper", "concept", "method", "project"}:
            topics.update(_tokenize(fm.get("title")))
            topics.update(_tokenize(fm.get("summary")))
        if fm.get("type") == "method":
            methods.add(str(fm.get("title") or path.stem))
        active = False
        for line in body.splitlines():
            heading = re.match(r"^#{2,4}\s+(.+)$", line)
            if heading:
                active = heading.group(1).strip().lower() in {"open questions", "open problems", "research questions", "gaps"}
                continue
            if active and line.strip().startswith(("- ", "* ")):
                open_questions.append(line.strip()[2:])
                topics.update(_tokenize(line))
    return {
        "topics": sorted(topics)[:30],
        "methods": sorted(methods)[:20],
        "open_questions": open_questions[:20],
        "anchor_ids": anchor_ids or [],
    }


def _score_candidate(candidate: dict[str, Any], profile: dict[str, Any], topic: str | None = None) -> tuple[float, list[str], list[str]]:
    profile_tokens = set(profile.get("topics") or []) | _tokenize(topic)
    haystack = " ".join(str(candidate.get(key, "")) for key in ("title", "abstract", "source"))
    candidate_tokens = _tokenize(haystack)
    overlap = sorted(profile_tokens & candidate_tokens)
    score = float(len(overlap))
    signals = [f"matched:{token}" for token in overlap[:8]]
    if candidate.get("signals", {}).get("citation_count"):
        score += min(float(candidate["signals"]["citation_count"]) / 1000.0, 1.0)
        signals.append("citation_count")
    return score, signals, overlap[:8]


def fetch_external_candidates(query: str | None, sources: list[str] | None, limit: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch a small external candidate set with stdlib clients.

    The function is intentionally narrow so tests can monkeypatch it and so MCP
    tools can degrade cleanly when providers fail.
    """
    candidates: list[dict[str, Any]] = []
    degraded: list[dict[str, Any]] = []
    query_text = query or ""
    for source in sources or []:
        if source == "arxiv":
            try:
                url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({
                    "search_query": f"all:{query_text}",
                    "start": 0,
                    "max_results": min(limit, 10),
                })
                with urllib.request.urlopen(url, timeout=20) as response:
                    xml = response.read()
                root = ET.fromstring(xml)
                ns = {"atom": "http://www.w3.org/2005/Atom"}
                for entry in root.findall("atom:entry", ns):
                    title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
                    summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip()
                    link = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
                    candidates.append({
                        "source": "arxiv",
                        "title": re.sub(r"\s+", " ", title),
                        "abstract": re.sub(r"\s+", " ", summary),
                        "url": link,
                        "arxiv_id": _clean_arxiv_id(link),
                        "retrieved_at": _now(),
                        "query": query_text,
                    })
            except Exception as exc:  # pragma: no cover - network path is mocked in tests
                degraded.append({"source": source, "error": str(exc)})
        elif source == "semantic_scholar":
            try:
                headers = {}
                api_key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
                if api_key:
                    headers["x-api-key"] = api_key
                url = "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode({
                    "query": query_text,
                    "limit": min(limit, 10),
                    "fields": "title,abstract,year,externalIds,citationCount,url",
                })
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=20) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                for item in payload.get("data", []) or []:
                    external_ids = item.get("externalIds") or {}
                    candidates.append({
                        "source": "semantic_scholar",
                        "title": item.get("title") or "Untitled",
                        "abstract": item.get("abstract") or "",
                        "year": item.get("year"),
                        "url": item.get("url"),
                        "arxiv_id": _clean_arxiv_id(external_ids.get("ArXiv")),
                        "doi": external_ids.get("DOI"),
                        "paperId": item.get("paperId"),
                        "signals": {"citation_count": item.get("citationCount") or 0},
                        "retrieved_at": _now(),
                        "query": query_text,
                    })
            except Exception as exc:  # pragma: no cover - network path is mocked in tests
                degraded.append({"source": source, "error": str(exc)})
        else:
            degraded.append({"source": source, "error": "unsupported network source"})
    return candidates[:limit], degraded


def _save_packet(root: Path, prefix: str, packet: dict[str, Any]) -> dict[str, Any]:
    out_dir = knowledge_graph_dir(root) / "evidence-packets"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"{prefix}-{stamp}.json"
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"action": "save_packet", "path": str(path), "id": "", "old_value_summary": None, "new_value_summary": prefix, "conflict_policy": "new_version"}


def _selected_ids(selected: list[str] | None) -> set[str]:
    return {str(item) for item in selected or []}


def discover_shortlist_prepare(
    root: str | Path,
    mode: str = "from_wiki",
    topic: str | None = None,
    anchor_ids: list[str] | None = None,
    candidates: list[dict[str, Any]] | None = None,
    candidate_file: str | None = None,
    allow_network: bool = False,
    network_sources: list[str] | None = None,
    limit: int = 12,
    max_chars: int = 12000,
    apply: bool = False,
    write_actions: list[str] | None = None,
    selected: list[str] | None = None,
    on_conflict: str = "error",
) -> dict[str, Any]:
    vault_root = _root(root)
    actions = _validate_options(on_conflict, write_actions)
    limit = max(0, min(int(limit), MAX_LIMIT))
    prof = _profile(vault_root, topic=topic, anchor_ids=anchor_ids)
    audit = _audit(allow_network, apply)
    raw_candidates = list(candidates or []) + _items_from_file(vault_root, candidate_file)
    if allow_network:
        fetched, degraded = fetch_external_candidates(topic or " ".join(prof["topics"][:5]), network_sources or [], limit)
        raw_candidates.extend(fetched)
        audit["degraded_sources"].extend(degraded)

    normalized = [_normalize_candidate(candidate) for candidate in raw_candidates]
    seen: set[str] = set()
    shortlist: list[dict[str, Any]] = []
    for candidate in normalized:
        if candidate["candidate_id"] in seen:
            continue
        seen.add(candidate["candidate_id"])
        score, signals, matched = _score_candidate(candidate, prof, topic=topic)
        status = _known_status(vault_root, candidate)
        shortlist.append({
            "candidate_id": candidate["candidate_id"],
            "rank": 0,
            "title": candidate["title"],
            "arxiv_id": candidate.get("arxiv_id", ""),
            "known_status": status,
            "score": score,
            "signals": signals,
            "matched_entities": matched,
            "suggested_next_action": "ingest" if status == "new" else "inspect_duplicate",
            "candidate": candidate,
        })
    shortlist.sort(key=lambda item: (-item["score"], item["title"]))
    for index, item in enumerate(shortlist[:limit], start=1):
        item["rank"] = index
    shortlist = shortlist[:limit]

    selected_set = _selected_ids(selected)
    if "ingest_papers" in actions:
        for item in shortlist:
            if item["candidate_id"] in selected_set:
                audit["planned_writes"].append({
                    "action": "ingest_papers",
                    "candidate_id": item["candidate_id"],
                    "title": item["title"],
                    "would_conflict": item["known_status"] != "new",
                })

    if apply and "ingest_papers" in actions:
        for item in shortlist:
            if item["candidate_id"] not in selected_set:
                continue
            if item["known_status"] != "new":
                if item["known_status"] == "possible_duplicate" or on_conflict == "error":
                    audit["conflicts"].append({"action": "ingest_papers", "candidate_id": item["candidate_id"], "reason": item["known_status"]})
                continue
            candidate = item["candidate"]
            fields = {key: candidate[key] for key in ("year", "arxiv_id", "doi", "domain", "ocean_relevance") if candidate.get(key) not in (None, "")}
            try:
                created = paper_ingest_scaffold(vault_root, item["title"], fields=fields, source_path=candidate.get("source_path"))
            except FileExistsError as exc:
                audit["conflicts"].append({"action": "ingest_papers", "candidate_id": item["candidate_id"], "reason": str(exc)})
                continue
            audit["applied_writes"].append({
                "action": "ingest_papers",
                "path": created["path"],
                "id": created["id"],
                "old_value_summary": None,
                "new_value_summary": item["title"],
                "conflict_policy": on_conflict,
            })

    result = {
        "status": "ok",
        "mode": mode,
        **audit,
        "profile": prof,
        "shortlist": [{key: value for key, value in item.items() if key != "candidate"} for item in shortlist],
        "handoff_prompt": "Review the shortlist, inspect duplicates, and choose explicit write_actions before persistence.",
    }
    if apply and "save_packet" in actions:
        audit_write = _save_packet(vault_root, "discover", {key: value for key, value in result.items() if key != "applied_writes"})
        result["applied_writes"].append(audit_write)
    return result


def _resolve_target(root: Path, target: str) -> tuple[dict[str, Any], bool]:
    try:
        return entity_read(root, target), True
    except (FileNotFoundError, ValueError):
        return {"id": "", "path": "", "frontmatter": {"title": target}, "body": str(target)}, False


def novelty_evidence_packet(
    target: str,
    root: str | Path,
    candidates: list[dict[str, Any]] | None = None,
    candidate_file: str | None = None,
    allow_network: bool = False,
    network_sources: list[str] | None = None,
    max_chars: int = 12000,
    apply: bool = False,
    write_actions: list[str] | None = None,
    proposed_scores: dict[str, int] | None = None,
    review_body: str | None = None,
    on_conflict: str = "error",
) -> dict[str, Any]:
    vault_root = _root(root)
    actions = _validate_options(on_conflict, write_actions)
    audit = _audit(allow_network, apply)
    target_entity, resolved = _resolve_target(vault_root, target)
    raw_candidates = list(candidates or []) + _items_from_file(vault_root, candidate_file)
    if allow_network:
        fetched, degraded = fetch_external_candidates(str(target_entity["frontmatter"].get("title") or target), network_sources or [], min(10, MAX_LIMIT))
        raw_candidates.extend(fetched)
        audit["degraded_sources"].extend(degraded)
    candidate_evidence = [_normalize_candidate(candidate) for candidate in raw_candidates]
    target_text = " ".join([str(target_entity["frontmatter"].get("title", "")), str(target_entity["frontmatter"].get("hypothesis", "")), target_entity.get("body", "")])
    related = entity_find(vault_root, entity_type="paper", query=str(target_entity["frontmatter"].get("title") or target), limit=5) if resolved else []
    risk_flags = []
    if not candidate_evidence and allow_network and audit["degraded_sources"]:
        risk_flags.append("external_search_degraded")
    if not candidate_evidence:
        risk_flags.append("no_external_candidates_supplied")

    if "update_target" in actions and resolved:
        for key, value in (proposed_scores or {}).items():
            old = target_entity["frontmatter"].get(key)
            audit["planned_writes"].append({"action": "update_target", "field": key, "old": old, "new": value, "would_conflict": old not in (None, "", value)})
    if "create_review" in actions:
        audit["planned_writes"].append({"action": "create_review", "target_id": target_entity.get("id", ""), "title": f"Novelty Review - {target_entity['frontmatter'].get('title')}"})

    if apply and "update_target" in actions and resolved and proposed_scores:
        safe_updates: dict[str, Any] = {}
        for key, value in proposed_scores.items():
            old = target_entity["frontmatter"].get(key)
            if old not in (None, "", value):
                audit["conflicts"].append({"action": "update_target", "field": key, "old": old, "new": value, "reason": "non-empty field differs"})
                continue
            safe_updates[key] = value
        if safe_updates:
            updated = entity_update(vault_root, target_entity["id"], fields=safe_updates)
            audit["applied_writes"].append({
                "action": "update_target",
                "path": updated["path"],
                "id": updated["id"],
                "old_value_summary": "selected fields",
                "new_value_summary": ",".join(sorted(safe_updates)),
                "conflict_policy": on_conflict,
            })
            target_entity = entity_read(vault_root, target_entity["id"])

    if apply and "create_review" in actions:
        title = f"Novelty Review - {target_entity['frontmatter'].get('title') or 'Free Text'}"
        if on_conflict == "new_version":
            title = f"{title} {_now()}"
        try:
            created = review_artifact_create(
                vault_root,
                title,
                target_id=target_entity.get("id") or None,
                rubric={"novelty": "1-5", "feasibility": "1-5", "wiki_grounding": "1-5"},
                review_body=review_body or "Novelty evidence packet review.",
                scores=proposed_scores or {},
            )
            audit["applied_writes"].append({
                "action": "create_review",
                "path": created["path"],
                "id": created["id"],
                "old_value_summary": None,
                "new_value_summary": title,
                "conflict_policy": on_conflict,
            })
        except FileExistsError as exc:
            audit["conflicts"].append({"action": "create_review", "reason": str(exc)})

    result = {
        "status": "ok",
        "target": target_entity,
        **audit,
        "local_evidence": {
            "supporting_context": target_text[: min(int(max_chars), MAX_CHARS)],
            "possible_prior_work": related,
            "related_failed_ideas": [],
            "related_open_questions": _profile(vault_root).get("open_questions", [])[:10],
        },
        "external_evidence": [candidate for candidate in candidate_evidence if candidate.get("source") != "manual"],
        "candidate_evidence": candidate_evidence,
        "risk_flags": risk_flags,
        "suggested_rubric": {"novelty": "1-5", "feasibility": "1-5", "wiki_grounding": "1-5"},
        "handoff_prompt": "Use the evidence packet to assign scores; persist only via explicit write_actions.",
    }
    if apply and "save_packet" in actions:
        result["applied_writes"].append(_save_packet(vault_root, "novelty", {key: value for key, value in result.items() if key != "applied_writes"}))
    return result


def _edge_id(from_id: str, edge_type: str, to_id: str) -> str:
    return f"{from_id.replace('/', '-') }--{edge_type}--{to_id.replace('/', '-')}"


def _edge_exists(root: Path, from_id: str, to_id: str, edge_type: str) -> bool:
    return any(edge.get("from") == from_id and edge.get("to") == to_id and edge.get("type") == edge_type for edge in load_edges(root, include_projected=False))


def citation_enrich_preview(
    paper_id: str,
    root: str | Path,
    references: list[dict[str, Any]] | None = None,
    citations: list[dict[str, Any]] | None = None,
    evidence_file: str | None = None,
    allow_network: bool = False,
    network_sources: list[str] | None = None,
    max_items: int = 50,
    apply: bool = False,
    write_actions: list[str] | None = None,
    selected_edges: list[str] | None = None,
    selected_papers: list[str] | None = None,
    on_conflict: str = "error",
) -> dict[str, Any]:
    vault_root = _root(root)
    actions = _validate_options(on_conflict, write_actions)
    audit = _audit(allow_network, apply)
    try:
        paper = entity_read(vault_root, paper_id)
    except (FileNotFoundError, ValueError) as exc:
        return {"status": "error", **audit, "error": str(exc)}

    file_data = _load_json_file(vault_root, evidence_file) if evidence_file else {}
    refs = list(references or []) + [item for item in (file_data.get("references", []) if isinstance(file_data, dict) else []) if isinstance(item, dict)]
    cits = list(citations or []) + [item for item in (file_data.get("citations", []) if isinstance(file_data, dict) else []) if isinstance(item, dict)]
    if allow_network:
        fetched, degraded = fetch_external_candidates(str(paper["frontmatter"].get("title") or paper_id), network_sources or [], min(int(max_items), MAX_LIMIT))
        refs.extend(fetched)
        audit["degraded_sources"].extend(degraded)

    matched_existing: list[dict[str, Any]] = []
    new_reference_candidates: list[dict[str, Any]] = []
    new_citation_candidates: list[dict[str, Any]] = []
    edge_preview: list[dict[str, Any]] = []
    for raw in refs[: min(int(max_items), MAX_LIMIT)]:
        candidate = _normalize_candidate(raw)
        match = _match_paper(vault_root, candidate)
        if match:
            matched_existing.append({"candidate_id": candidate["candidate_id"], "id": match["id"], "title": match["title"]})
            edge_preview.append({
                "edge_id": _edge_id(paper["id"], "cites", match["id"]),
                "from_id": paper["id"],
                "to_id": match["id"],
                "type": "cites",
                "would_be_duplicate": _edge_exists(vault_root, paper["id"], match["id"], "cites"),
                "confidence": "medium",
                "source": candidate.get("source", "manual"),
            })
        else:
            new_reference_candidates.append(candidate)
    for raw in cits[: min(int(max_items), MAX_LIMIT)]:
        candidate = _normalize_candidate(raw)
        match = _match_paper(vault_root, candidate)
        if match:
            matched_existing.append({"candidate_id": candidate["candidate_id"], "id": match["id"], "title": match["title"]})
            edge_preview.append({
                "edge_id": _edge_id(match["id"], "cites", paper["id"]),
                "from_id": match["id"],
                "to_id": paper["id"],
                "type": "cites",
                "would_be_duplicate": _edge_exists(vault_root, match["id"], paper["id"], "cites"),
                "confidence": "medium",
                "source": candidate.get("source", "manual"),
            })
        else:
            new_citation_candidates.append(candidate)

    selected_edge_ids = _selected_ids(selected_edges)
    if "apply_edges" in actions:
        audit["planned_writes"].extend({"action": "apply_edges", **edge} for edge in edge_preview if edge["edge_id"] in selected_edge_ids)

    if apply and "apply_edges" in actions:
        for edge in edge_preview:
            if edge["edge_id"] not in selected_edge_ids:
                continue
            if _edge_exists(vault_root, edge["from_id"], edge["to_id"], edge["type"]):
                continue
            result = edge_add(vault_root, edge["from_id"], edge["to_id"], edge["type"], evidence=f"citation_enrich_preview:{edge['source']}", confidence=edge["confidence"])
            if result["status"] == "ok":
                audit["applied_writes"].append({
                    "action": "apply_edges",
                    "path": str(knowledge_graph_dir(vault_root) / "edges.jsonl"),
                    "id": edge["edge_id"],
                    "old_value_summary": None,
                    "new_value_summary": f"{edge['from_id']} cites {edge['to_id']}",
                    "conflict_policy": on_conflict,
                })

    result = {
        "status": "ok",
        "paper": paper,
        **audit,
        "matched_existing": matched_existing,
        "new_reference_candidates": new_reference_candidates,
        "new_citation_candidates": new_citation_candidates,
        "edge_preview": edge_preview,
        "missing_metadata": [],
        "handoff_prompt": "Inspect edge_preview and pass selected_edges with apply_edges to persist citations.",
    }
    if apply and "save_packet" in actions:
        result["applied_writes"].append(_save_packet(vault_root, "citation-preview", {key: value for key, value in result.items() if key != "applied_writes"}))
    return result
