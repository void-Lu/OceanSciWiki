# Ocean Wiki MCP 实施计划

> 用户已明确要求跳过规格审阅，直接实现。本计划保存于 `docs/spec/`，执行时使用 TDD。

## 成功标准

- `tools/` 下存在可导入的 `ocean_wiki_mcp` 包和 `ocean_wiki_server.py` 入口。
- `.mcp.json` 可用 Python stdio 启动 MCP server。
- `vault_stats`、`entity_*`、`edge_*`、`graph_*`、`vault_lint`、`context_compile` 有测试覆盖。
- `pytest` 全部通过。
- 不改动或迁移现有 Vault 笔记。
- 第二阶段新增功能严格遵守 `wiki/99_Templates/Schemas/ocean-note.schema.json`；不得生成 schema enum 之外的 `type`。
- 不引入 Chroma、embedding RAG、外部 LLM API key 或 Review LLM 配置。

## 任务

### 任务 1：测试与项目配置

- 创建 `pyproject.toml`，配置 pytest 的 `pythonpath = ["tools"]`。
- 创建测试文件：
  - `tools/ocean_wiki_mcp/tests/test_frontmatter_vault.py`
  - `tools/ocean_wiki_mcp/tests/test_graph_lint_context.py`
- 先运行测试，预期因模块不存在失败。

### 任务 2：核心 Vault 与 frontmatter

- 实现：
  - `config.py`
  - `frontmatter.py`
  - `vault.py`
- 覆盖：slug 安全、entity create/read/update/find、wikilink resolve、schema summary。

### 任务 3：图谱、lint 与 context

- 实现：
  - `graph.py`
  - `linting.py`
  - `context.py`
- 覆盖：edge add/query/dedup、projection、lint report、context_brief。

### 任务 4：MCP server 与配置

- 实现：
  - `server.py`
  - `ocean_wiki_server.py`
- 创建：
  - `.mcp.json`
  - `.vscode/mcp.json`
  - `.github/copilot-instructions.md`
  - `requirements.txt`
- 验证 server 模块可导入，工具函数可调用。

### 任务 5：最终验证

- 运行完整 pytest。
- 运行 VS Code 错误检查。
- 检查 Git diff，确认只新增预期文件。

## 第二阶段任务：AutoSci 生命周期能力移植

### 任务 6：schema 合规映射

- 编写 `docs/spec/ocean-wiki-mcp-phase2-spec.md`。
- 将 AutoSci 的 `idea`、`experiment` 等概念映射为现有 schema 类型：
  - idea → `type: project, kind: idea`
  - experiment → `type: project, kind: experiment`
  - design/report → `type: generated`
  - review artifact → `type: review`
- 为 paper scaffold 自动补齐当前 schema 条件必填字段。

### 任务 7：生命周期工具

- 新增 `lifecycle.py`。
- 实现本地、离线、会话内模型 handoff 工具：
  - `prepare_paper_source`
  - `paper_ingest_scaffold`
  - `idea_create`
  - `experiment_create`
  - `experiment_design_create`
  - `experiment_result_record`
  - `review_artifact_create`
  - `report_create`
  - `session_llm_handoff`
  - `query_graph_nl`
  - `wiki_maturity_assess`
  - `open_questions_rebuild`
  - `log_operation`
  - `pipeline_progress_save`

### 任务 8：可视化工具

- 新增 `visualize.py`。
- 实现：
  - `obsidian_graph_config`
  - `canvas_view_generate`
  - `visualization_recommendations`
- 可视化生成物只从本地图谱读数据，不修改 source-of-truth graph 文件。

### 任务 9：验证二阶段约束

- 新增二阶段 pytest，先 RED 后 GREEN。
- 验证新增创建工具生成的文档 `type` 均属于当前 schema enum。
- 验证 `vault_lint()` 对测试样例无 red 级错误。
- 扫描禁用关键词：`Chroma`、`embedding`、`OPENAI_API_KEY`、`ANTHROPIC_API_KEY`。
