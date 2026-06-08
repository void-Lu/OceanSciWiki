# Ocean Wiki MCP

轻量级、离线优先的 [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) 服务端，为海洋科学 Obsidian Vault 提供 LLM 可调用的知识管理工具。

## 特性

- **33 个 MCP 工具** — 覆盖实体 CRUD、图谱操作、证据包、上下文编译、生命周期管理、可视化
- **离线优先** — 不依赖外部 LLM API，所有操作在本地完成
- **Schema 驱动** — 基于 frontmatter 和 JSON Schema 的实体类型系统（论文、数据集、概念、区域、变量、方法、仪器、物种等）
- **知识图谱** — 类型化边、邻域查询、frontmatter 投影图谱重建
- **Vault Lint** — frontmatter 校验、slug 检查、断链检测、图谱 dangling edge 检查
- **上下文编译** — 将 vault 内容编译为紧凑的 LLM 上下文包

## 项目结构

```
research/
├── tools/
│   ├── ocean_wiki_server.py          # MCP 入口
│   └── ocean_wiki_mcp/
│       ├── __init__.py
│       ├── config.py                 # 实体类型与 schema 配置
│       ├── frontmatter.py            # frontmatter 解析与校验
│       ├── vault.py                  # 实体 CRUD、vault 统计、wikilink 解析
│       ├── graph.py                  # 图谱边操作、邻域查询、投影重建
│       ├── linting.py                # vault lint
│       ├── context.py                # LLM 上下文编译
│       ├── lifecycle.py              # idea/实验/综述/报告/论文摄入生命周期
│       ├── evidence.py               # 证据包（发现、新颖性、引用富化）
│       ├── visualize.py              # Obsidian 图谱可视化配置
│       ├── server.py                 # FastMCP 服务端 & 工具注册
│       └── tests/                    # 测试
├── docs/spec/                        # 规格文档
├── wiki/                             # Obsidian Vault 知识内容
├── raw/                              # 原始材料（不入库）
├── pyproject.toml
└── requirements.txt
```

## 安装

要求 Python >= 3.11。

```bash
# 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # Linux/macOS

# 安装依赖
pip install -r requirements.txt
```

## 配置

通过环境变量 `OCEAN_WIKI_ROOT` 指定 vault 根目录。

### VS Code / Cursor 集成

已在 `.mcp.json` 和 `.vscode/mcp.json` 中预配置：

```json
{
  "servers": {
    "ocean-wiki": {
      "type": "stdio",
      "command": "${workspaceFolder}\\.venv\\Scripts\\python.exe",
      "args": ["${workspaceFolder}\\tools\\ocean_wiki_server.py"],
      "cwd": "${workspaceFolder}",
      "env": {
        "OCEAN_WIKI_ROOT": "${workspaceFolder}"
      }
    }
  }
}
```

### Claude Desktop 集成

```json
{
  "mcpServers": {
    "ocean-wiki": {
      "command": "python",
      "args": ["path/to/tools/ocean_wiki_server.py"],
      "cwd": "path/to/research",
      "env": {
        "OCEAN_WIKI_ROOT": "path/to/research"
      }
    }
  }
}
```

## 可用工具

### Vault 管理
| 工具 | 说明 |
| --- | --- |
| `vault_stats` | 返回 vault 实体、inbox、图谱计数 |
| `vault_lint` | 检查 frontmatter、slug、断链、图谱完整性 |
| `schema_get` | 获取 Ocean Wiki JSON Schema 摘要 |

### 实体操作
| 工具 | 说明 |
| --- | --- |
| `entity_find` | 按类型、关键词、标签查找实体 |
| `entity_read` | 读取实体的 frontmatter 和 Markdown 正文 |
| `entity_create` | 创建符合 schema 的新实体笔记 |
| `entity_update` | 更新 frontmatter 字段或追加列表字段 |
| `wikilink_resolve` | 解析 wikilink 到对应实体 |

### 图谱操作
| 工具 | 说明 |
| --- | --- |
| `edge_add` | 幂等地添加类型化图谱边 |
| `edge_query` | 遍历邻域节点 |
| `graph_stats` | 返回节点与边的计数 |
| `graph_rebuild_projected` | 从 frontmatter 引用重建投影图谱边 |

### 上下文与生命周期
| 工具 | 说明 |
| --- | --- |
| `context_compile` | 编译紧凑的 LLM 上下文包 |
| `prepare_paper_source` | 准备本地论文源清单 |
| `paper_ingest_scaffold` | 创建 schema 合规的论文脚手架笔记 |
| `idea_create` | 创建 idea 项目笔记 |
| `experiment_create` | 创建实验项目笔记 |
| `experiment_design_create` | 生成实验设计文档（关联 idea） |
| `experiment_result_record` | 记录实验结果并更新笔记 |
| `review_artifact_create` | 创建 schema 合规的综述产物 |
| `report_create` | 创建生成的报告笔记 |
| `session_llm_handoff` | 返回当前对话模型的上下文交接 |
| `query_graph_nl` | 为自然语言问题准备图谱感知上下文 |
| `wiki_maturity_assess` | 评估本地 wiki 成熟度 |
| `open_questions_rebuild` | 从笔记中重建开放问题列表 |
| `log_operation` | 追加操作日志条目 |
| `pipeline_progress_save` | 保存流水线进度快照 |

### 证据包（Phase 3）
| 工具 | 说明 |
| --- | --- |
| `discover_shortlist_prepare` | 准备待读论文证据包，支持受控摄入 |
| `novelty_evidence_packet` | 为审查目标准备新颖性证据包 |
| `citation_enrich_preview` | 预览引用富化结果并选择性持久化图谱边 |

### 可视化
| 工具 | 说明 |
| --- | --- |
| `canvas_view_generate` | 从本地图谱生成 Obsidian Canvas 视图 |
| `obsidian_graph_config` | 为图谱实体生成颜色配置 |
| `visualization_recommendations` | 推荐图谱探索 Obsidian 插件 |

## Vault 结构

```
wiki/
  01_Papers/       论文实体（按年份分组）
  02_Datasets/     数据集实体（Argo、ERA5、HYCOM 等）
  03_Concepts/     概念实体（混合层、中尺度涡 等）
  04_Regions/      区域实体（黑潮、南海、南大洋 等）
  05_Variables/    变量实体（SST、盐度、叶绿素 等）
  06_Methods/      方法实体（EOF、机器学习、遥感 等）
  07_Instruments/  仪器实体（CTD、ADCP、Argo 等）
  08_Species/      物种实体（浮游植物、珊瑚 等）
  09_Projects/     个人研究项目
  10_Reviews/      实体综述
  11_Generated/    AI 生成产物
  99_Templates/    笔记模板与 Schema
```

详见 [wiki/VaultStructure.md](wiki/VaultStructure.md)。

## 开发

```bash
# 运行测试
pytest

# 手动启动 MCP 服务（stdio 模式）
python tools/ocean_wiki_server.py
```

## 技术栈

- **Python 3.11+**
- **[FastMCP](https://github.com/jlowin/fastmcp)** — MCP 服务端框架
- **PyYAML** — 配置解析
- **Pytest** — 测试框架
