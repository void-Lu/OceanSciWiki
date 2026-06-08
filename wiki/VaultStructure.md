# Ocean Science LLM Wiki 目录结构

这个 Vault 采用两层顶级结构：

- `raw/`：存原始数据、全文材料、PDF、压缩包、网页抓取结果、未加工输入。
- `wiki/`：存知识数据，包括论文笔记、实体笔记、项目、综述、AI 生成结果、模板和 schema。

论文仍然是重要入口，但不作为唯一组织中心。真正的知识图谱中心是数据集、区域、变量、方法、仪器、物种和概念。

```text
research/

raw/
    00_Inbox/

wiki/
    01_Papers/
    02_Datasets/
    03_Concepts/
    04_Regions/
    05_Variables/
    06_Methods/
    07_Instruments/
    08_Species/
    09_Projects/
    10_Reviews/
    11_Generated/
    99_Templates/
    VaultStructure.md
```

## 顶层职责

| 目录 | 用途 | 规则 |
| --- | --- | --- |
| `raw/` | 原始输入层 | 只保存未经整理或未经知识化的材料 |
| `wiki/` | 知识实体层 | 只保存可链接、可检索、可被 LLM 使用的知识笔记 |

## raw 目录

```text
raw/
    00_Inbox/
        2026/
```

`raw/00_Inbox/` 是所有新材料的入口。这里可以放：

- PDF
- 全文 Markdown
- 网页抓取结果
- 数据压缩包
- 临时下载文件
- 尚未整理的材料

不要在 `raw/` 里写知识总结。材料被处理后，再在 `wiki/` 里创建对应的知识实体笔记。

## wiki 目录

| 目录 | 类型 | 用途 |
| --- | --- | --- |
| `wiki/01_Papers/` | 论文实体 | 每篇论文一个 Markdown 文件，按年份分组 |
| `wiki/02_Datasets/` | 数据集实体 | Argo、ERA5、HYCOM、CMEMS、MODIS 等 |
| `wiki/03_Concepts/` | 概念实体 | 混合层、上升流、中尺度涡、温跃层等 |
| `wiki/04_Regions/` | 区域实体 | 黑潮、南海、东海、太平洋、南大洋等 |
| `wiki/05_Variables/` | 变量实体 | SST、盐度、叶绿素、氧、营养盐、pCO2、pH |
| `wiki/06_Methods/` | 方法实体 | EOF、小波、机器学习、资料同化、遥感反演 |
| `wiki/07_Instruments/` | 仪器实体 | CTD、ADCP、Argo、Glider、Mooring、卫星 |
| `wiki/08_Species/` | 物种实体 | 浮游植物、鱼类、珊瑚、细菌等 |
| `wiki/09_Projects/` | 个人项目 | 自己的研究问题、实验、想法、参考文献 |
| `wiki/10_Reviews/` | 综述产物 | 围绕实体自动生成或人工维护的综述 |
| `wiki/11_Generated/` | AI 产物 | 实体抽取、知识图谱、论文摘要、趋势分析 |
| `wiki/99_Templates/` | 模板与规范 | 笔记模板、metadata schema、命名规则 |

## 图谱目标

理想链接结构：

```text
Paper
 │
 ├── Dataset
 ├── Region
 ├── Variable
 ├── Method
 ├── Instrument
 ├── Species
 └── Concept
```

例如：

```text
Kuroshio Mixed Layer Paper
        │
        ├── [[Kuroshio]]
        ├── [[Mixed Layer Depth]]
        ├── [[Argo]]
        ├── [[Sea Surface Temperature]]
        ├── [[EOF]]
        └── [[Mesoscale Eddy]]
```

## 使用原则

- `raw/` 保存材料，不保存知识判断。
- `wiki/` 保存知识，不混放未处理原始材料。
- `wiki/01_Papers/` 记录论文摘要和实体链接，但不要让论文成为唯一组织中心。
- 实体笔记优先沉淀到 `wiki/02_Datasets/` 到 `wiki/08_Species/`。
- `wiki/09_Projects/` 放自己的研究推进过程，不和文献原文混放。
- `wiki/10_Reviews/` 放实体级综述，可由 AI 周期性生成。
- `wiki/11_Generated/` 放 AI 自动产物，避免污染人工知识库。

