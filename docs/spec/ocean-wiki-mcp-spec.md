# Ocean Wiki MCP 规格

日期：2026-06-09

## 目标

为当前 Obsidian Vault（`d:/Obsidian Vault/research`）搭建一套轻量、离线优先、可由 MCP 客户端调用的 LLM Wiki 工具。实现方案采用方案 B：参考 AutoSci 的底层设计（schema/frontmatter/typed graph/context compile/lint），但不照搬其完整研究生命周期。

## 范围

第一版包含：

- Vault 统计与 schema 摘要。
- 实体查找、读取、创建、更新与 wikilink 解析。
- 图谱边写入、去重、邻域查询、frontmatter 投影图谱重建。
- Vault lint，包括 frontmatter、slug、断链、图谱 dangling edge。
- 面向 LLM 的上下文编译。
- Python FastMCP stdio server。

第一版不包含：

- 批量迁移或重命名现有 Vault 文件。
- 删除或破坏性清理。
- LLM API 调用、Review LLM、每日论文推荐。
- embedding / Chroma / RAG 索引。

## 目录约定

工具脚本存放在 `tools/`，参考 AutoSci 将核心能力集中在工具目录内：

```text
tools/
  ocean_wiki_server.py
  ocean_wiki_mcp/
    __init__.py
    config.py
    frontmatter.py
    vault.py
    graph.py
    linting.py
    context.py
    server.py
    tests/
      test_frontmatter_vault.py
      test_graph_lint_context.py
```

MCP 配置：

- `.mcp.json`：参考 AutoSci 根目录 MCP 配置。
- `.vscode/mcp.json`：供 VS Code MCP 调试使用。
- 两份 MCP 配置均显式设置 `OCEAN_WIKI_ROOT=${workspaceFolder}`，避免 server 在不同启动目录下误判 Vault 根目录。

生成物：

```text
wiki/11_Generated/KnowledgeGraph/
  edges.jsonl
  projected_edges.jsonl
  context_brief.md
  lint_report.json
```

## 实体类型映射

| 实体类型 | Vault 目录 |
| --- | --- |
| `paper` | `wiki/01_Papers/`，可按年份分组 |
| `dataset` | `wiki/02_Datasets/` |
| `concept` | `wiki/03_Concepts/` |
| `region` | `wiki/04_Regions/` |
| `variable` | `wiki/05_Variables/` |
| `method` | `wiki/06_Methods/` |
| `instrument` | `wiki/07_Instruments/` |
| `species` | `wiki/08_Species/` |
| `project` | `wiki/09_Projects/` |
| `review` | `wiki/10_Reviews/` |
| `generated` | `wiki/11_Generated/` |

实体 ID 格式为 `<type>/<slug>`，例如 `paper/phase-transitions-noisy-transformer`。

## MCP 工具面

### Vault / Schema

- `vault_stats()`：返回实体数量、raw inbox 数量、图谱边数量。
- `vault_lint()`：检查结构问题并写入 `lint_report.json`。
- `schema_get()`：返回 schema 摘要。

### Entity

- `entity_find(type=None, query=None, tags=None, limit=20)`。
- `entity_read(path_or_id)`。
- `entity_create(type, title, fields=None, body=None)`。
- `entity_update(path_or_id, fields=None, append_fields=None)`。
- `wikilink_resolve(name)`。

### Graph

- `edge_add(from_id, to_id, type, evidence=None, confidence=None)`。
- `edge_query(node_id, depth=1, direction="both", edge_types=None)`。
- `graph_rebuild_projected()`。
- `graph_stats()`。

### Context

- `context_compile(topic_or_entity=None, purpose="general", max_chars=8000)`。

## 设计约束

- 写操作必须使用安全路径解析，禁止越界写入 Vault 根目录之外。
- slug 必须兼容 Windows 文件名规则：拒绝非法字符、控制字符、ADS 冒号、保留设备名、尾随点/空格。
- 图谱写入必须幂等，同一 `(from,to,type)` 不重复写入。
- `related_to` 作为对称边存储，端点排序。
- frontmatter 投影边只写入 `projected_edges.jsonl`，不污染人工维护的 `edges.jsonl`。
- lint 只报告问题，不自动修改用户笔记。

## 测试策略

采用 TDD：

1. 先写 pytest 测试并确认失败。
2. 实现最小代码使测试通过。
3. 运行完整测试与静态错误检查。

测试覆盖：

- frontmatter 解析与序列化。
- slug 安全校验与 wikilink 解析。
- 实体创建/读取/搜索/更新。
- 图谱边写入、去重、投影、邻域查询。
- lint 与 context compile。
- MCP server 工具注册入口。
