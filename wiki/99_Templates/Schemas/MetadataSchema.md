# Ocean Science Metadata Schema

所有 `wiki/` 下的 Markdown 知识笔记使用 YAML frontmatter。schema 的目标是让 Obsidian、Dataview、LLM Wiki、GraphRAG 和自动综述生成都能稳定读取实体关系。

`raw/` 下的原始材料可以没有 metadata；只有当材料被知识化后，才需要在 `wiki/` 下创建对应实体笔记。

## 通用字段

```yaml
---
id: 20260609-000000
title: Note Title
type: concept
status: seed
created: 2026-06-09
updated: 2026-06-09
aliases: []
tags: []
summary:
confidence: medium
review_after:

papers: []
datasets: []
regions: []
variables: []
methods: []
instruments: []
species: []
concepts: []
projects: []
reviews: []
---
```

## 核心字段

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | 是 | 稳定 ID，推荐 `YYYYMMDD-HHMMSS` |
| `title` | string | 是 | 实体或笔记标题 |
| `type` | enum | 是 | 笔记类型 |
| `status` | enum | 是 | 生命周期状态 |
| `created` | date | 是 | 创建日期 |
| `updated` | date | 是 | 最近实质更新日期 |
| `aliases` | string[] | 否 | 同义名、缩写、英文/中文别名 |
| `tags` | string[] | 否 | Obsidian 标签 |
| `summary` | string | 否 | 一句话摘要 |
| `confidence` | enum | 否 | 当前内容可信度 |
| `review_after` | date | 否 | 下次复查日期 |

## 关系字段

这些字段是知识图谱的主干。值建议使用 Obsidian wiki link，例如 `[[Argo]]`、`[[Kuroshio]]`。

| 字段 | 连接到 | 说明 |
| --- | --- | --- |
| `papers` | `wiki/01_Papers/` | 相关论文 |
| `datasets` | `wiki/02_Datasets/` | 使用或讨论的数据集 |
| `regions` | `wiki/04_Regions/` | 研究区域 |
| `variables` | `wiki/05_Variables/` | 观测或模拟变量 |
| `methods` | `wiki/06_Methods/` | 分析、建模或反演方法 |
| `instruments` | `wiki/07_Instruments/` | 观测仪器或平台 |
| `species` | `wiki/08_Species/` | 相关物种或类群 |
| `concepts` | `wiki/03_Concepts/` | 相关概念 |
| `projects` | `wiki/09_Projects/` | 相关个人项目 |
| `reviews` | `wiki/10_Reviews/` | 相关综述 |

## 枚举

### `type`

- `paper`
- `dataset`
- `concept`
- `region`
- `variable`
- `method`
- `instrument`
- `species`
- `project`
- `review`
- `generated`

### `status`

- `seed`：刚创建，未整理
- `active`：持续维护或正在推进
- `draft`：已有结构但未完成
- `review`：等待复查
- `stable`：相对稳定，可被引用
- `archived`：已归档
- `dropped`：已放弃

### `confidence`

- `low`
- `medium`
- `high`

## 类型扩展字段

### Paper

```yaml
---
type: paper
authors: []
year:
journal:
doi:
url:
pdf:
raw_files: []
research_question:
core_findings: []
limitations: []
---
```

### Dataset

```yaml
---
type: dataset
provider:
data_format: []
spatial_resolution:
temporal_resolution:
time_coverage:
variables: []
qc_notes:
access_url:
license:
raw_files: []
---
```

### Region

```yaml
---
type: region
region_type:
lat_range:
lon_range:
water_depth:
major_currents: []
major_processes: []
---
```

### Variable

```yaml
---
type: variable
symbol:
unit:
standard_name:
observed_by: []
derived_from: []
common_datasets: []
---
```

### Method

```yaml
---
type: method
method_family:
inputs: []
outputs: []
assumptions: []
strengths: []
limitations: []
---
```

### Instrument

```yaml
---
type: instrument
platform_type:
measures: []
sampling_resolution:
deployment_context:
qc_notes:
---
```

### Species

```yaml
---
type: species
taxonomy:
common_names: []
habitat:
ecological_role:
observed_by: []
---
```

### Project

```yaml
---
type: project
status: active
research_questions: []
hypotheses: []
datasets: []
methods: []
outputs: []
---
```

