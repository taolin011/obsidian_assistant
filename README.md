# LLM Wiki Collector

一个基于 MCP（Model Context Protocol）的网页收集器，为 Karpathy-style LLM Wiki 个人知识库提供内容采集能力。

## 项目定位

```
┌─────────────────────────────────────────────────────────────────┐
│                 LLM Wiki 知识管理架构                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  收集层 (本项目)          │  知识层 (LLM + AGENT.md)            │
│  ═══════════════          │  ════════════════════════            │
│                           │                                     │
│  网页 URL                 │  raw/ (不可变原料)                   │
│    │                      │    │                                │
│    ▼                      │    ▼ (Ingest 工作流)                │
│  MCP collect_content      │  wiki/sources/   来源摘要           │
│    │                      │  wiki/entities/  实体页             │
│    ▼                      │  wiki/concepts/  概念页             │
│  raw/<domain>/articles/   │  wiki/index.md   全局索引           │
│                           │  wiki/hot.md     会话热缓存         │
│                           │                                     │
└─────────────────────────────────────────────────────────────────┘
```

**本 MCP 只负责"快速捕获"** — 从网页提取完整正文、元数据和图片，存入 `raw/` 目录。

**知识提炼由 LLM 完成** — 通过 AGENT-workflows.md 定义的 Ingest 流程，LLM 阅读 raw/ 原料后生成结构化的 wiki 页面。

## MCP 工具

| 工具 | 功能 |
|------|------|
| `collect_content` | 收集网页内容到 `raw/<domain>/articles/` |
| `list_domains` | 列出已配置的知识域 |

## 架构

```
src/mind/
├── config/          # 配置管理（wiki_path + domains）
├── extractors/      # 内容提取器
│   └── sites/       # 站点特化提取器（微信、知乎、通用网页）
└── mcp/             # MCP 工具层（2 个工具）
```

## 数据流

```
collect_content(url, html, domain?)
    │
    ▼
Extractor (Web / Wechat / Zhihu)
→ 提取 title, content, author, date, images
    │
    ▼
ImageHandler → 下载图片到 raw/<domain>/assets/
    │
    ▼
生成 LLM Wiki 兼容 frontmatter:
  type: raw-article
  tags: [unprocessed]
    │
    ▼
写入 raw/<domain>/articles/{title}_{date}.md
```

## 技术栈

| 分类 | 技术 | 用途 |
|------|------|------|
| 语言 | Python 3.13 | 主语言 |
| 包管理 | uv | 依赖管理 |
| MCP 框架 | mcp (FastMCP) | 向 AI 暴露工具接口 |
| 网页提取 | trafilatura | 智能正文提取 |
| HTML 解析 | BeautifulSoup4 | 元数据和结构化内容提取 |
| HTTP 客户端 | httpx | 异步图片下载 |
| 配置管理 | PyYAML | YAML 配置解析 |

## 运行说明

### 环境准备

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
```

### 配置

编辑 `config.yaml`：

```yaml
wiki_path: "/path/to/your/obsidian-vault"

domains:
  tech:
    name: "技术学习"
    description: "编程、架构、工具链"
  work:
    name: "工作"
    description: "项目管理、方案设计"
```

### 启动 MCP Server

```bash
uv run python server.py
```

### 配合 AI 客户端使用

在 MCP 客户端中配置本项目作为 MCP Server，即可通过 AI 对话收集网页内容到 `raw/` 目录。

## 与 LLM Wiki Skill 的配合

本项目为 LLM Wiki 知识库的**收集入口**：

1. **收集**：通过 MCP `collect_content` 或 Obsidian Web Clipper 将内容存入 `raw/`
2. **Ingest**：LLM 按照 `AGENT-workflows.md` 定义的流程，将 `raw/` 内容提炼到 `wiki/`
3. **查询**：LLM 通过 `wiki/index.md` + `wiki/hot.md` 自主导航回答问题
4. **体检**：定期执行 `lint` 检查知识库健康状态

### 域自动创建

Ingest 时如果发现内容不属于任何已有域，LLM 会自动：
1. 提议新域（ID + 名称 + 描述）
2. 创建完整目录结构
3. 更新 AGENT.md 域表格 + wiki/index.md

### _inbox 机制

收集时未指定 domain 的内容存入 `raw/_inbox/articles/`，ingest 时由 LLM 判定域并移动到正确位置。
