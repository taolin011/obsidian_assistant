# Design: MCP → LLM Wiki 收集层适配

## 架构总览

```
用户浏览器
    │ (Web Clipper 或 MCP)
    ▼
┌──────────────────────────────────────────┐
│  MCP Server (2 Tools)                    │
│                                          │
│  collect_content │ list_domains           │
└────────┬─────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────┐
│  Extractors (保留)                        │
│  Web / Wechat / Zhihu                    │
│  + ImageHandler                          │
└────────┬─────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────┐
│  raw/<domain>/                           │
│  ├── articles/  ← collect_content 写入   │
│  ├── papers/                             │
│  ├── transcripts/                        │
│  ├── data/                               │
│  └── assets/    ← 图片本地化             │
└──────────────────────────────────────────┘
         │
         │ (Ingest 工作流 — LLM 自主执行)
         ▼
┌──────────────────────────────────────────┐
│  wiki/<domain>/                          │
│  ├── sources/   ← 来源摘要              │
│  ├── entities/  ← 实体页                │
│  ├── concepts/  ← 概念页                │
│  ├── comparisons/                        │
│  └── maps/                               │
└──────────────────────────────────────────┘
```

## 决策记录

### D1: collect_content 只写 raw/，不写 wiki/

收集和知识提炼是两个独立阶段。MCP 负责"快速捕获"，ingest 负责"深度理解"。

### D2: domain 由用户传入，无默认值时存入 `raw/_inbox/articles/`

- 用户指定 domain → 存入 `raw/<domain>/articles/`
- 未指定 domain → 存入 `raw/_inbox/articles/`（inbox 是待分类区）
- Ingest 时 LLM 判定域并移动文件

### D3: Frontmatter 格式对齐 Web Clipper 模板

```yaml
---
type: raw-article
title: "提取的标题"
url: "原始 URL"
author: "作者"
published: "发布日期"
clipped: 2025-05-05
domain: "tech"           # 或空字符串（待分类）
site_type: "wechat"      # web | wechat | zhihu
word_count: 3500
tags: [unprocessed]
---
```

### D4: Ingest 工作流中可新建 domain

当 LLM 在 ingest 阶段发现内容不属于任何已有域时：
1. 在 AGENT.md 域表格中新增一行
2. 创建 `raw/<new_domain>/` 和 `wiki/<new_domain>/` 完整目录结构
3. 在 `wiki/index.md` 新增分区
4. 在 `wiki/log.md` 记录
5. 继续正常 ingest

### D5: 删除所有 query 工具

LLM 通过 `wiki/index.md` + `wiki/hot.md` 自主导航，语义理解能力远超程序化 grep。

## 文件变更计划

### 删除
- `src/mind/mcp/tools_query.py` — 全部删除
- `src/mind/mcp/tools_topic.py` — 全部删除
- `src/mind/router/engine.py` — 删除（不再需要关键词路由）
- `src/mind/router/writer.py` — 删除（不再写 context/）
- `src/mind/formatters/obsidian.py` — 删除（收集阶段不格式化）
- `src/mind/formatters/template/article.py` — 删除

### 重构
- `src/mind/mcp/__init__.py` — 只注册 collect_content + list_domains
- `src/mind/mcp/tools_content.py` — 重写 collect_content 逻辑，新增 list_domains
- `src/mind/mcp/state.py` — 简化，去掉 TopicManager
- `src/mind/config/setting.py` — 简化配置（只需 domains + raw_dir）
- `config.yaml` — 重写为域配置

### 保留
- `src/mind/extractors/` — 全部保留（Web/Wechat/Zhihu/ImageHandler）
- `src/mind/extractors/models.py` — 保留 ExtractedContent/ExtractedImage

### 新增
- 无新 Python 文件（功能精简）

## 配置文件新格式

```yaml
# config.yaml
wiki_path: "/Users/toln/Documents/Obsidian Vault"

domains:
  tech:
    name: "技术学习"
    description: "编程、架构、工具链"
  work:
    name: "工作"
    description: "项目管理、方案设计"
  life:
    name: "生活"
    description: "阅读、健身、个人思考"
```
