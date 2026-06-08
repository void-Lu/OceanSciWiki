# Ocean Wiki MCP 三阶段规格：联网研究发现与受控写入工具

日期：2026-06-09

## 目标

在第二阶段 Ocean Wiki MCP 的本地 entity / graph / lifecycle / visualization 工具基础上，增补一组“研究发现、证据评估、受控写入”能力，用于回答三类高频问题：

- 我下一步该读哪些论文？
- 一个想法的新颖性和相邻工作证据是什么？
- 已有论文的引用、被引和相关文献线索有哪些？

本阶段允许 MCP server 主动联网下载论文、调用外部 API 或搜索 Web；也允许在显式参数控制下自动调用 `paper_ingest_scaffold`，或改写现有 paper / project / review / generated 笔记。所有写入都必须可审计、可回滚思考、禁止静默覆盖。

## 范围

本阶段新增三个核心 MCP 工具：

- `discover_shortlist_prepare`
- `novelty_evidence_packet`
- `citation_enrich_preview`

三个工具都采用同一结构：

1. 收集本地 wiki 证据。
2. 可选地联网检索或读取调用方提供的外部候选。
3. 归一化、去重、排序和生成 evidence packet。
4. 可选地执行明确请求的写入动作。
5. 返回完整的证据、写入计划、实际写入、冲突和降级信息。

## 明确不做

- 不引入 embedding、Chroma、向量数据库或长期 RAG 索引。
- 不把 AutoSci 的完整 `/daily-arxiv`、`/ideate`、`/novelty`、`/exp-*` 工作流整体搬进 MCP。
- 不在缺少显式参数时修改既有 wiki/entity/graph 文件。
- 不静默覆盖已有笔记、字段、图谱边或 generated artifact。
- 不把 API key、tokens、SMTP secrets 或外部服务凭据写入 vault。

## 联网与外部 API 策略

允许的外部来源：

- arXiv：论文元数据、PDF、TeX source。
- Semantic Scholar：paper metadata、citations、references、recommendations。
- Crossref：DOI 元数据。
- OpenAlex：开放 bibliographic metadata。
- Web search：通用网页检索结果。
- 调用方显式提供的 DeepXiv、Review LLM 或其他 provider 结果。

联网参数必须显式出现在工具输入中，例如：

```python
allow_network: bool = False
network_sources: list[str] = []
```

当 `allow_network=False` 时，工具只能读取本地 wiki 和调用方传入的候选。  
当 `allow_network=True` 时，工具可以按 `network_sources` 调用外部 API 或下载论文。  
当外部 API 缺少 key 或请求失败时，工具必须降级运行并在 `degraded_sources` 中说明。

所有联网结果都必须记录来源字段：

```json
{
  "source": "arxiv|semantic_scholar|crossref|openalex|web|manual|other",
  "retrieved_at": "2026-06-09T00:00:00Z",
  "query": "",
  "url": "",
  "provider_id": ""
}
```

## 受控写入策略

本阶段允许工具自动写入，但必须满足以下规则。

### 写入开关

任何写入都必须由显式参数启用：

```python
apply: bool = False
write_actions: list[str] = []
```

允许的 `write_actions`：

- `save_packet`：保存 evidence packet 到 generated 目录。
- `ingest_papers`：对选中的论文调用 `paper_ingest_scaffold`。
- `create_review`：调用 `review_artifact_create` 保存评审证据。
- `update_target`：更新目标 project / paper / generated / review 的指定字段。
- `apply_edges`：将确认后的 citation / semantic edge 写入图谱。

当 `apply=False` 时，工具只能返回 `planned_writes`，不得写文件。  
当 `apply=True` 时，工具只能执行 `write_actions` 中列出的动作。

### 禁止静默覆盖

任何写入前必须做冲突检测。冲突包括：

- 目标文件已存在且内容不同。
- 目标 frontmatter 字段已有非空值且新值不同。
- 目标 section 已存在且不是工具可识别的托管块。
- 待写入 edge 与已有 edge 语义冲突。
- 候选论文与已存在 paper 可能重复但缺少稳定 ID。

冲突处理策略由参数控制：

```python
on_conflict: str = "error"  # error | append | merge | new_version
```

- `error`：默认策略；发现冲突即停止对应写入并返回 `conflicts`。
- `append`：只允许追加到明确的工具托管 section 或 list 字段。
- `merge`：只允许对 list/set 类字段做去重合并，不覆盖 scalar 字段。
- `new_version`：创建新文件或新 generated artifact，文件名带时间戳或短 hash。

禁止 `overwrite` 策略。确需覆盖时，应由调用方先读取旧内容并调用更底层的显式更新工具。

### 响应中的审计字段

所有工具响应必须包含：

```json
{
  "external_network": true,
  "writes_enabled": false,
  "planned_writes": [],
  "applied_writes": [],
  "conflicts": [],
  "degraded_sources": []
}
```

`applied_writes` 每项必须包含：

```json
{
  "action": "save_packet|ingest_papers|create_review|update_target|apply_edges",
  "path": "",
  "id": "",
  "old_value_summary": null,
  "new_value_summary": "",
  "conflict_policy": "error|append|merge|new_version"
}
```

## 数据来源

本地来源：

- `wiki/01_Papers/`
- `wiki/03_Concepts/`
- `wiki/06_Methods/`
- `wiki/09_Projects/`
- `wiki/10_Reviews/`
- `wiki/11_Generated/KnowledgeGraph/`
- `raw/00_Inbox/`

外部候选输入格式：

```json
{
  "source": "manual|arxiv|semantic_scholar|crossref|openalex|web|deepxiv|other",
  "title": "Paper title",
  "authors": ["A", "B"],
  "year": 2026,
  "arxiv_id": "2606.00000",
  "doi": null,
  "url": "https://...",
  "abstract": "...",
  "pdf_url": "",
  "source_url": "",
  "signals": {
    "citation_count": 0,
    "venue": "",
    "reason": ""
  }
}
```

## 新增 MCP 工具

### `discover_shortlist_prepare`

用途：从本地 wiki 状态、外部检索和可选候选输入中生成“下一步阅读”候选清单，并可按显式写入动作 ingest 选中的 paper scaffold。

签名：

```python
discover_shortlist_prepare(
    root: str | None = None,
    mode: str = "from_wiki",
    topic: str | None = None,
    anchor_ids: list[str] | None = None,
    candidates: list[dict] | None = None,
    candidate_file: str | None = None,
    allow_network: bool = False,
    network_sources: list[str] | None = None,
    limit: int = 12,
    max_chars: int = 12000,
    apply: bool = False,
    write_actions: list[str] | None = None,
    selected: list[str] | None = None,
    on_conflict: str = "error",
) -> dict
```

模式：

- `from_wiki`：根据最近 paper、concept、method、project 和 open questions 生成阅读兴趣画像。
- `from_topic`：围绕 topic 做本地匹配，并在允许联网时检索外部候选。
- `from_anchors`：围绕一组已知 paper/entity 检索相邻文献和局部上下文。
- `from_candidates`：对调用方提供的候选论文做去重、相关性排序和 ingest 风险预检。

写入行为：

- `save_packet`：保存 shortlist packet。
- `ingest_papers`：仅对 `selected` 中列出的候选调用 `paper_ingest_scaffold`。
- `create_review`：保存一次 reading recommendation review。

返回：

```json
{
  "status": "ok",
  "mode": "from_candidates",
  "external_network": true,
  "writes_enabled": false,
  "profile": {
    "topics": [],
    "methods": [],
    "open_questions": [],
    "anchor_ids": []
  },
  "shortlist": [
    {
      "candidate_id": "arxiv:2606.00000",
      "rank": 1,
      "title": "",
      "arxiv_id": "",
      "known_status": "new|known|possible_duplicate",
      "score": 0.0,
      "signals": [],
      "matched_entities": [],
      "suggested_next_action": "read|ingest|inspect_duplicate|ignore"
    }
  ],
  "planned_writes": [],
  "applied_writes": [],
  "conflicts": [],
  "degraded_sources": [],
  "handoff_prompt": ""
}
```

排序信号：

- topic/method/concept 文本重叠。
- 与 open questions / gaps 的匹配。
- 与 anchor paper 的 frontmatter 引用关系。
- 与已存在 paper 的标题、arXiv ID、DOI、slug 去重结果。
- citation、venue、source reason、freshness 等外部弱信号。

### `novelty_evidence_packet`

用途：为一个 idea、project 或自由文本想法生成新颖性判断证据包，并可按显式写入动作保存 review artifact 或更新目标字段。

签名：

```python
novelty_evidence_packet(
    target: str,
    root: str | None = None,
    candidates: list[dict] | None = None,
    candidate_file: str | None = None,
    allow_network: bool = False,
    network_sources: list[str] | None = None,
    max_chars: int = 12000,
    apply: bool = False,
    write_actions: list[str] | None = None,
    proposed_scores: dict[str, int] | None = None,
    review_body: str | None = None,
    on_conflict: str = "error",
) -> dict
```

输入解释：

- `target` 可以是 `project/<slug>`、wiki path、Obsidian wikilink、标题或自由文本想法。
- 如果 `target` 能解析为本地实体，则读取其 frontmatter、body、邻接图和相关 open questions。
- 如果解析失败，则将其作为自由文本 idea，并使用本地检索、外部检索和候选输入。

写入行为：

- `save_packet`：保存 novelty evidence packet。
- `create_review`：调用 `review_artifact_create` 保存证据、rubric、review_body 和 scores。
- `update_target`：只允许更新明确列出的字段，例如 `novelty_score`、`review_score`、`risk_flags`、`last_reviewed`。

`update_target` 禁止修改正文主体，除非目标 section 是工具托管块：

```markdown
<!-- ocean-wiki:novelty-review:start -->
...
<!-- ocean-wiki:novelty-review:end -->
```

返回：

```json
{
  "status": "ok",
  "target": {},
  "external_network": true,
  "writes_enabled": false,
  "local_evidence": {
    "supporting_context": [],
    "possible_prior_work": [],
    "related_failed_ideas": [],
    "related_open_questions": []
  },
  "external_evidence": [],
  "candidate_evidence": [],
  "risk_flags": [],
  "suggested_rubric": {
    "novelty": "1-5",
    "feasibility": "1-5",
    "wiki_grounding": "1-5"
  },
  "planned_writes": [],
  "applied_writes": [],
  "conflicts": [],
  "degraded_sources": [],
  "handoff_prompt": ""
}
```

默认情况下该工具不输出最终 novelty score；如果调用方传入 `proposed_scores`，工具可在 `create_review` 或 `update_target` 动作中持久化这些评分，但必须记录评分来源为调用方提供。

风险标记示例：

- `possible_duplicate_title`
- `weak_wiki_grounding`
- `known_failed_direction`
- `missing_evaluation_path`
- `external_search_degraded`

### `citation_enrich_preview`

用途：为 paper 主动获取或接收 references/citations 证据，生成引用关系预览，并可在显式启用时写入图谱边或 ingest 新 paper scaffold。

签名：

```python
citation_enrich_preview(
    paper_id: str,
    root: str | None = None,
    references: list[dict] | None = None,
    citations: list[dict] | None = None,
    evidence_file: str | None = None,
    allow_network: bool = False,
    network_sources: list[str] | None = None,
    max_items: int = 50,
    apply: bool = False,
    write_actions: list[str] | None = None,
    selected_edges: list[str] | None = None,
    selected_papers: list[str] | None = None,
    on_conflict: str = "error",
) -> dict
```

输入：

- `paper_id` 必须解析为本地 paper。
- `references` 表示该 paper 引用的论文候选。
- `citations` 表示引用该 paper 的论文候选。
- `evidence_file` 可指向调用方准备好的 JSON 文件，内含 references/citations。
- 当 `allow_network=True` 时，可按 arXiv ID、DOI 或标题查询外部 citation metadata。

写入行为：

- `save_packet`：保存 citation preview packet。
- `apply_edges`：仅写入 `selected_edges` 中列出的边。
- `ingest_papers`：仅为 `selected_papers` 中列出的新候选调用 `paper_ingest_scaffold`。

返回：

```json
{
  "status": "ok",
  "paper": {},
  "external_network": true,
  "writes_enabled": false,
  "matched_existing": [],
  "new_reference_candidates": [],
  "new_citation_candidates": [],
  "edge_preview": [
    {
      "edge_id": "paper-a--cites--paper-b",
      "from_id": "paper/a",
      "to_id": "paper/b",
      "type": "cites",
      "would_be_duplicate": false,
      "confidence": "medium",
      "source": "semantic_scholar"
    }
  ],
  "missing_metadata": [],
  "planned_writes": [],
  "applied_writes": [],
  "conflicts": [],
  "degraded_sources": [],
  "handoff_prompt": ""
}
```

`apply_edges` 必须幂等：同一 `(from_id, to_id, type)` 已存在时不得重复写入；如果已有边证据不同，只能按 `append` 或 `merge` 规则追加 evidence，不得覆盖原 evidence。

## 生成物约定

当 `save_packet` 启用时，只允许写入：

```text
wiki/11_Generated/KnowledgeGraph/evidence-packets/
  discover-<timestamp>.json
  novelty-<slug-or-hash>-<timestamp>.json
  citation-preview-<paper-slug>-<timestamp>.json
```

`save_packet` 一律使用 `new_version` 命名，不覆盖旧 evidence packet。

自动 ingest 的 paper scaffold 仍遵循现有目录规则：

```text
wiki/01_Papers/<year>/<slug>.md
```

当自动 ingest 的候选只是被引用论文、基础方法论文或跨领域背景论文，并且外部证据或调用方输入明确表明它不是海洋科学相关论文时，工具可以写入：

- `ocean_relevance: false`
- 或 `domain: non-ocean`

此类非海洋引用论文仍应尽量保存 `title`、`doi`、`year`、`arxiv_id` 等通用文献信息；但不得强制要求 `ocean_basin`、`sea_region`、`depth_range_m`、`study_period`、`data_type`、`variables`、`topic` 等海洋科学专属字段。工具不得为了满足 schema 而伪造海洋字段。

如果目标 paper 文件已存在：

- 稳定 ID 匹配：返回 `known`，不重复创建。
- 稳定 ID 冲突：返回 `conflicts`，不写。
- 只有标题相似：返回 `possible_duplicate`，除非 `on_conflict="new_version"`，否则不写。

## 与现有工具的关系

- `context_compile`：提供通用上下文；三阶段工具提供任务定向证据包。
- `query_graph_nl`：准备自然语言问答上下文；三阶段工具准备可排序、可审查、可联网扩展的结构化证据。
- `paper_ingest_scaffold`：负责写入 paper；三阶段工具可以在 `apply=True` 且 `write_actions` 包含 `ingest_papers` 时调用它。
- `review_artifact_create`：可保存 evidence packet 形成的评审；三阶段工具可以在 `create_review` 动作中调用它。
- `entity_update`：可更新明确字段；三阶段工具只能在 `update_target` 动作中调用它。
- `edge_add`：负责写入图谱边；`citation_enrich_preview` 可以在 `apply_edges` 动作中调用它。

## 去重规则

候选论文按以下字段去重，优先级从高到低：

1. DOI 完全匹配。
2. arXiv ID 规范化后匹配，去除 `arXiv:` 前缀和版本号。
3. Semantic Scholar paperId / OpenAlex ID 等 provider ID 匹配。
4. 标题规范化匹配：小写、去标点、压缩空白。
5. slug 近似匹配。

去重结果分为：

- `known`：确定已存在同一论文。
- `possible_duplicate`：标题高度相似但缺少稳定 ID。
- `new`：未找到本地匹配。
- `conflict`：稳定 ID 或标题指向不同实体，禁止自动写入。

## 错误处理

- `candidate_file` 或 `evidence_file` 越界到 vault root 之外时拒绝读取。
- JSON 结构不合法时返回 `status: "error"` 与可读错误。
- `paper_id` 无法解析时，`citation_enrich_preview` 必须报错且不联网。
- `target` 无法解析时，`novelty_evidence_packet` 可退化为自由文本模式。
- 外部 API 失败时返回 `degraded_sources`，并尽量用本地证据继续。
- 写入冲突必须返回 `conflicts`，不得静默覆盖。
- `limit`、`max_chars`、`max_items` 必须有上限，避免 MCP 响应过大。

## 测试策略

采用 TDD：

1. 新增失败测试，确认 server 暴露三个工具名。
2. 测试候选输入的 DOI / arXiv / provider ID / title 去重。
3. 测试 `discover_shortlist_prepare` 能从本地 wiki open questions、外部候选和可 mock 的网络结果生成排序证据。
4. 测试 `discover_shortlist_prepare(apply=True, write_actions=["ingest_papers"])` 只 ingest `selected` 候选。
5. 测试 `novelty_evidence_packet` 对本地 project 和自由文本 target 都能返回 handoff prompt。
6. 测试 `novelty_evidence_packet` 仅在 `create_review` 或 `update_target` 显式启用时写入。
7. 测试 `citation_enrich_preview` 默认只返回 edge preview。
8. 测试 `citation_enrich_preview(apply=True, write_actions=["apply_edges"])` 只写入 `selected_edges` 且幂等。
9. 测试已存在文件、已有非空字段、已有 section 的冲突检测。
10. 测试 `on_conflict="append"` 和 `on_conflict="merge"` 不覆盖 scalar 字段。
11. 测试非法路径、非法 JSON、无法解析 paper 的错误路径。
12. 网络调用使用 mock，不依赖真实外部服务。

## 验收标准

- MCP `TOOL_FUNCTIONS` 包含：
  - `discover_shortlist_prepare`
  - `novelty_evidence_packet`
  - `citation_enrich_preview`
- 三个工具返回值均包含：
  - `external_network`
  - `writes_enabled`
  - `planned_writes`
  - `applied_writes`
  - `conflicts`
  - `degraded_sources`
- `allow_network=False` 时不发起任何网络请求。
- `apply=False` 时不修改任何 wiki/entity/graph 文件。
- `apply=True` 时只执行 `write_actions` 明确列出的写入动作。
- 所有写入都有冲突检测；发现冲突时不得静默覆盖。
- 自动 ingest 必须复用 `paper_ingest_scaffold`，不得手写 paper 页面绕过 schema。
- 自动 review 必须复用 `review_artifact_create`。
- 自动 edge 写入必须复用 `edge_add` 并保持幂等。
- `pytest` 全部通过。
