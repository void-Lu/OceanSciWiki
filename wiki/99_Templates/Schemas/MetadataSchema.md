# Ocean Science Metadata Schema

`wiki/` 下的知识笔记使用 YAML frontmatter。schema 按三层设计：

1. 论文级 metadata：论文身份、阅读状态、研究问题、核心贡献。
2. 海洋科学实体级 metadata：领域、主题、区域、深度、时间、生态环境。
3. 数据/观测级 metadata：变量、CF standard name、数据类型、平台、仪器、方法、模型和分辨率。

这个设计参考 CF Convention、ISO 19115、Darwin Core/PANGAEA 的思路：变量和时空可比性、地理空间元数据、生物生态观测记录、以及时间/空间/深度地理引用。`raw/` 下的原始材料可以没有 metadata；只有被知识化后，才在 `wiki/` 下创建实体笔记。

## Paper Metadata

论文笔记优先使用这一版 frontmatter：

```yaml
---
type: paper
title: ""
aliases: []
doi: ""
year:
authors: []
journal: ""
status: unread
priority: 3

domain: ""
topic: []
keywords: []
research_question: ""
core_contribution: ""

ocean_basin: []
sea_region: []
location_name: []
lat_range: []
lon_range: []
depth_range_m: []
water_layer: []

study_period: ""
season: []
temporal_resolution: ""

data_type: []
dataset: []
variables: []
cf_standard_names: []
platform: []
instrument: []
method: []
model: []
resolution: ""

taxa: []
species: []
ecosystem: []
habitat: []

concepts: []
related_papers: []
cites_key_papers: []
supports: []
contradicts: []
extends: []
used_by_projects: []

summary_status: raw
confidence: medium
llm_notes: ""
created:
updated:
raw_files: []
---
```

## Paper 必填字段

论文笔记强制必填这 12 个字段：

```yaml
type:
title:
doi:
year:
domain:
topic:
ocean_basin:
sea_region:
depth_range_m:
study_period:
data_type:
variables:
```

其中 `type` 必须为 `paper`。如果字段暂时未知，也应保留字段并用空字符串或空数组表示未知，方便后续自动补全。

## 字段分层

### 论文级

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `type` | enum | `paper`、`dataset`、`concept`、`method`、`region`、`variable`、`species`、`instrument`、`project`、`review`、`generated` |
| `title` | string | 论文或实体标题 |
| `aliases` | string[] | 同义名、缩写、中文/英文别名 |
| `doi` | string | DOI，论文必填 |
| `year` | integer | 出版年份，论文必填 |
| `authors` | string[] | 作者 |
| `journal` | string | 期刊或来源 |
| `status` | enum | `unread`、`skimming`、`summarized`、`reviewed`、`evergreen` |
| `priority` | integer | 阅读或处理优先级，1-5 |
| `research_question` | string | 论文回答的问题 |
| `core_contribution` | string | 核心贡献 |

### 海洋科学实体级

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `domain` | enum/string | 领域，如 `physical_oceanography`、`marine_biology`、`biogeochemistry`、`geology`、`climate`、`remote_sensing` |
| `topic` | string[] | 主题标签 |
| `keywords` | string[] | 关键词 |
| `ocean_basin` | string[] | `Pacific`、`Atlantic`、`Indian`、`Southern`、`Arctic` |
| `sea_region` | string[] | South China Sea、Kuroshio、Japan Sea 等 |
| `location_name` | string[] | 站位、航次区域、海域名称 |
| `lat_range` | number[] | `[min, max]` |
| `lon_range` | number[] | `[min, max]` |
| `depth_range_m` | number[] | `[min, max]`，单位米 |
| `water_layer` | string[] | `surface`、`mixed_layer`、`thermocline`、`mesopelagic`、`benthic` |
| `study_period` | string | 研究时间段，如 `1998-2020` |
| `season` | string[] | `spring`、`summer`、`autumn`、`winter`、`monsoon`、`ENSO` |
| `ecosystem` | string[] | `coral_reef`、`estuary`、`deep_sea`、`coastal`、`open_ocean` |
| `habitat` | string[] | 栖息地或生态位 |

### 数据/观测级

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `temporal_resolution` | string | `hourly`、`daily`、`monthly`、`annual`、`cruise-based` |
| `data_type` | string[] | `in_situ`、`satellite`、`model`、`reanalysis`、`experiment`、`meta_analysis` |
| `dataset` | string[] | 数据集名称，如 Argo、ERA5、HYCOM、CMEMS |
| `variables` | string[] | SST、salinity、chlorophyll-a、pCO2、DO、nutrients 等 |
| `cf_standard_names` | string[] | CF 标准变量名，如 `sea_water_temperature` |
| `platform` | string[] | `ship`、`mooring`、`Argo`、`glider`、`buoy`、`satellite`、`ROV`、`AUV` |
| `instrument` | string[] | CTD、ADCP、fluorometer、sediment trap 等 |
| `method` | string[] | 分析、建模、统计或反演方法 |
| `model` | string[] | 数值模式或机器学习模型 |
| `resolution` | string | 空间/时间/模型分辨率说明 |

## 知识图谱字段

| 字段 | 说明 |
| --- | --- |
| `concepts` | 相关概念实体 |
| `related_papers` | 相关论文 |
| `cites_key_papers` | 关键被引论文 |
| `supports` | 支持的结论或实体 |
| `contradicts` | 反驳或冲突的结论 |
| `extends` | 扩展的工作、方法或概念 |
| `used_by_projects` | 使用该知识的个人项目 |

## LLM 处理字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `summary_status` | enum | `raw`、`llm_summary`、`human_checked` |
| `confidence` | enum | `low`、`medium`、`high` |
| `llm_notes` | string | LLM 处理备注 |
| `created` | date | 创建日期 |
| `updated` | date | 最近更新日期 |
| `raw_files` | string[] | 指向 `raw/` 下原始材料 |

## 论文正文模板

```markdown
# {{title}}

## 一句话结论

## 研究问题

## 核心贡献

## 研究区域

## 数据与方法

## 关键变量

## 主要发现

## 局限性

## 可复用知识点

## 相关概念
- [[]]

## 相关论文
- [[]]
```

## 拆解原则

海洋科学论文不要只存摘要，应拆成：

```text
区域 × 深度 × 时间 × 变量 × 方法 × 结论
```

这样后续可以跨论文回答类似问题：

```text
黑潮区混合层深度变化和叶绿素有什么关系？
```

系统可以沿着 `sea_region`、`depth_range_m`、`study_period`、`variables`、`method`、`core_contribution` 跨论文检索，而不是只返回几篇相似摘要。
