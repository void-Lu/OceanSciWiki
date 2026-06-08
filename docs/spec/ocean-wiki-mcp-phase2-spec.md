# Ocean Wiki MCP 二阶段规格：AutoSci 生命周期能力移植

日期：2026-06-09

## 目标

在第一阶段 Ocean Wiki MCP 的本地 entity / graph / lint / context 基础上，参考 AutoSci 的研究生命周期能力，加入论文摄取支架、idea/project 管理、实验设计与结果记录、审查/报告、open questions、操作日志、pipeline 进度和 Obsidian 可视化导出。

本阶段明确不做：

- 不引入 Chroma、embedding、向量数据库或 RAG 索引。
- 不新增 LLM API key、Review LLM key、DeepXiv token、SMTP key 等配置。
- MCP server 不主动调用外部模型。需要模型判断/写作的步骤只生成结构化 handoff/context，由当前会话内模型完成内容生成后再调用写入工具。

## Schema 合规硬约束

当前 Vault 的单一事实源是：

- `wiki/99_Templates/Schemas/ocean-note.schema.json`

所有新增工具生成的 Markdown 笔记必须满足现有 schema 的 `type` 枚举，禁止新增 `idea`、`experiment`、`output` 等非 schema 类型。

因此二阶段对象映射如下：

| AutoSci 概念 | Ocean Wiki schema type | Vault 目录 | 区分字段 |
| --- | --- | --- | --- |
| idea | `project` | `wiki/09_Projects/` | `kind: idea` |
| experiment | `project` | `wiki/09_Projects/` | `kind: experiment` |
| experiment design | `generated` | `wiki/11_Generated/` | `kind: experiment_design` |
| paper plan / pipeline report | `generated` | `wiki/11_Generated/` | `kind: report` |
| review artifact | `review` | `wiki/10_Reviews/` | `kind: artifact_review` |
| paper ingest scaffold | `paper` | `wiki/01_Papers/<year>/` | schema-required paper fields |

### Paper 默认字段

`paper_ingest_scaffold` 必须填充 paper 条件必填字段：

- `type: paper`
- `title`
- `doi`
- `year`
- `domain`
- `topic`
- `ocean_basin`
- `sea_region`
- `depth_range_m`
- `study_period`
- `data_type`
- `variables`

未知值使用 schema 合规的空值/空数组，例如 `doi: null`、`year: null`、`domain: ""`、`topic: []`。

### 非海洋引用论文例外

如果某篇 paper 只是作为引用文献、背景方法或跨领域基础工作存在，并非海洋科学研究对象，则可以显式标记为非海洋相关：

- `ocean_relevance: false`
- 或 `domain: non-ocean`

带有上述标记的 paper 仍必须保留通用 bibliographic 元数据，例如 `type`、`title`、`doi`、`year`；但海洋科学专属 YAML 字段可以非必填：

- `domain`
- `topic`
- `ocean_basin`
- `sea_region`
- `depth_range_m`
- `study_period`
- `data_type`
- `variables`

`vault_lint()` 不应因为这些非海洋引用论文缺少上述海洋专属字段而报 red 级 schema 错误。未显式标记为非海洋相关的 paper 仍按海洋科学 paper 约束检查。

## 二阶段新增 MCP 工具

### 论文摄取支架

- `prepare_paper_source(source, title=None, arxiv_id=None)`
  - 对本地 `.md` / `.tex` / `.pdf` / 目录生成 prepared manifest。
  - 不下载 arXiv，不调用 S2，不解析 embedding。
  - 对 PDF 只记录 source metadata 与 handoff 提示；标题/arXiv ID 由会话内模型读 PDF 后传入。
- `paper_ingest_scaffold(title, fields=None, source_path=None, body=None)`
  - 创建 schema 合规 paper 笔记。
  - 将 `source_path` 写入 `raw_files`。

### Idea / Project / Experiment

- `idea_create(title, hypothesis=None, fields=None, body=None)`
  - 创建 `type: project, kind: idea` 的项目笔记。
- `experiment_create(title, linked_idea=None, fields=None, body=None)`
  - 创建 `type: project, kind: experiment` 的项目笔记。
  - 如果 `linked_idea` 存在，添加 `tested_by` 图谱边。
- `experiment_design_create(idea_id, title=None, blocks=None, body=None)`
  - 创建 `type: generated, kind: experiment_design` 文档。
  - `blocks` 仅作为结构化字段，不调用 LLM。
- `experiment_result_record(experiment_id, outcome, result_summary, body=None)`
  - 更新实验项目的 `outcome`、`result_summary`、`status`，并追加/替换结果 section。

### 审查、报告、会话内模型 handoff

- `review_artifact_create(title, target_id=None, rubric=None, review_body=None, scores=None)`
  - 创建 `type: review, kind: artifact_review`。
  - review 内容由会话内模型提供。
- `report_create(title, kind="report", fields=None, body=None)`
  - 创建 `type: generated` 报告文档。
- `session_llm_handoff(task, target_id=None, purpose="review", max_chars=8000)`
  - 返回 prompt/context/expected_schema，供当前会话内模型继续执行。
  - 不进行任何外部 LLM 调用。
- `query_graph_nl(question, max_chars=8000)`
  - 返回图谱邻域、相关实体和建议回答提示，由会话内模型合成答案。

### 知识状态、日志、pipeline

- `wiki_maturity_assess()`
  - 返回 cold/warm/hot、覆盖度、paper/project/idea/experiment/edge 指标。
- `open_questions_rebuild()`
  - 扫描常见 section（Open Questions / Open problems / Research Questions / Gaps）并写入 `wiki/11_Generated/KnowledgeGraph/open_questions.md`。
- `log_operation(message, category="general")`
  - 追加 `wiki/11_Generated/KnowledgeGraph/operation_log.md`。
- `pipeline_progress_save(stage, status, details=None)`
  - 写入 `wiki/11_Generated/KnowledgeGraph/pipeline-progress.md` 和 JSON snapshot。

### 可视化导出

- `obsidian_graph_config()`
  - 生成 `.obsidian/graph.json` 的实体颜色分组。
  - 只覆盖 graph.json；不覆盖用户已有 app.json。
- `canvas_view_generate(focus=None, depth=2)`
  - 生成 Obsidian Canvas 文件到 `wiki/11_Generated/KnowledgeGraph/canvases/`。
  - 从 `edges.jsonl` + `projected_edges.jsonl` 读取，不改变图谱源数据。

## 边类型扩展

新增边类型：

- `tested_by`
- `evaluates`
- `invalidates`
- `reports_on`
- `plans`

## 测试策略

继续 TDD：

1. 先写二阶段 pytest，确认新增模块/工具不存在导致 RED。
2. 实现最小功能。
3. 完整运行 pytest。
4. 运行 VS Code 错误检查。
5. 用真实 Vault 做只读/安全写入烟测。

## 验收标准

- 所有新增创建工具生成的笔记 `type` 均属于现有 schema enum。
- `vault_lint()` 对新增样例文档不产生 red 级 schema/必填字段错误。
- MCP `TOOL_FUNCTIONS` 包含新增工具。
- 不出现 `Chroma`、`embedding`、`OPENAI_API_KEY`、`ANTHROPIC_API_KEY` 等新增运行时依赖或配置。
