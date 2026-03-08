# Obsidian Assistant

一个基于 MCP（Model Context Protocol）的个人知识管理助手，通过 AI 对话自动收集网页内容、创建笔记，并输出为 Obsidian 兼容的 Markdown 格式。

## 项目概述

Obsidian Assistant 将 AI 对话能力与知识管理结合，核心功能包括：

- **网页内容收集** — 支持微信公众号、知乎、通用网页等来源，自动提取正文、元数据和图片
- **笔记快速创建** — 通过 AI 对话直接创建结构化笔记
- **知识库查询** — 跨主题搜索、按时间检索、获取主题 Context
- **主题管理** — 动态创建/更新/删除主题，支持层级标签体系，自动从内容推断主题

输出为 Obsidian 兼容的 Markdown 文件（含 YAML Frontmatter、WikiLinks 双链、层级标签），可直接用 Obsidian 打开管理。

## 架构

```
用户 AI 对话
      │
      ▼
 MCP Tool 调用
      │
      ├── collect_content ──→ SiteExtractor ──→ ImageHandler ──→ ObsidianFormatter ──→ 保存
      ├── add_note ──────────────────────────→ ObsidianFormatter ──→ 保存
      ├── get_context / query_context / search_recent ──→ 读取知识库
      └── list_topics / manage_topic ──→ TopicManager
```

### 数据目录

```
data/
├── raw/collect/                         # 网页收集的原始内容
├── context/                             # 知识库（Obsidian Vault）
│   ├── __created/{topic}/               # 手动创建的笔记
│   └── __collected/{site_type}/{topic}/ # 收集的内容
│       └── assets/images/               # 本地化的图片
└── topics.json                          # 动态主题持久化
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
| 输出格式 | Obsidian Markdown | YAML Frontmatter + WikiLinks |

## 主要模块

```
src/mind/
├── config/          # 配置管理
├── collects/        # 数据采集器（基类）
├── extractors/      # 内容提取器
│   └── sites/       # 站点特化提取器（微信、知乎、通用网页）
├── formatters/      # Obsidian 格式化
│   └── template/    # 模板系统
├── mcp/             # MCP 工具层（AI 交互接口）
├── router/          # 内容路由引擎
└── topic/           # 主题管理器
```

### 模块说明

| 模块 | 说明 |
|------|------|
| **config** | 基于 dataclass 的配置体系，从 `config.yaml` 加载主题、路由策略、目录配置 |
| **extractors** | 策略模式按站点选择提取器。`WechatExtractor` 处理公众号，`ZhihuExtractor` 处理知乎，`WebExtractor` 处理通用网页。`ImageHandler` 负责图片本地化 |
| **formatters** | `ObsidianFormatter` 生成含 YAML Frontmatter、层级标签、WikiLinks 双链的 Markdown。`ArticleTemplate` 提供文章渲染模板 |
| **mcp** | 通过 FastMCP 注册 6 个工具：`collect_content`、`add_note`、`get_context`、`query_context`、`search_recent`、`list_topics`、`manage_topic` |
| **router** | `RouterEngine` 基于关键词匹配将内容路由到对应主题，`ContextWriter` 将结果写入磁盘 |
| **topic** | `TopicManager` 管理主题的 CRUD、自动推断、层级标签构建、相似度计算和合并建议 |

## 运行说明

### 环境准备

```bash
# 安装 uv（如果尚未安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 安装依赖
uv sync
```

### 配置

编辑 `config.yaml` 设置主题和数据目录：

```yaml
context:
  core_topics:
    - name: "ai"
      description: "人工智能相关"
      keywords: ["ai", "llm", "gpt", "agent"]

sync:
  raw_dir: "data/raw"
  context_dir: "data/context"
```

### 启动 MCP Server

```bash
uv run mcp run src/mind/mcp/__init__.py
```

### 配合 AI 客户端使用

在 Claude Desktop 或其他 MCP 客户端中配置本项目作为 MCP Server，即可通过 AI 对话调用收集、查询、管理等工具。


## 核心数据流
数据进入 (1 种方式):
═══════════════════

 网页收集:  URL/HTML       ──→ Extractors        ──→ Markdown ──→ __collected/

                                    │
                     ┌──────────────┴──────────────┐
                     ▼                              ▼
              RouterEngine                    TopicManager
              (关键词匹配打分)                (自动发现主题)
                     │                              │
              title × 2 + content + tags     关键词 → 预定义映射
              ──→ score > 0.3 → 匹配         ──→ 创建 DynamicTopic
                     │                              │
                     └──────────────┬───────────────┘
                                    ▼
                             ObsidianFormatter
                          (Frontmatter + 标签 + 链接)
                                    ▼
                              Markdown 文件

## 整体架构
 ┌─────────────────────────────────────────────────────────────────────┐
 │                       Claude Code / AI Agent                        │
 │                    (200K context = 你的知识库引擎)                    │
 └──────────────────────────────┬──────────────────────────────────────┘
                                │ MCP Protocol (stdio/sse)
                                ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │                     MCP Server  (12 Tools)                          │
 │                                                                      │
 │  sync_data  │ list_topics │ get_context │ query_context              │
 │  search_recent │ add_note │ collect_content │ manage_topic           │
 │  create_ship_plan │ track_iteration │ export_plan_to_ppt            │
 │  list_ship_plans                                                     │
 └──────┬────────────┬──────────────┬───────────────┬──────────────────┘
        │            │              │               │
        ▼            ▼              ▼               ▼
 ┌──────────┐ ┌───────────┐ ┌────────────┐ ┌───────────────┐
 │Collectors│ │Extractors │ │   Router   │ │   Topics      │
 │          │ │           │ │            │ │               │
 │• Feishu  │ │• Web      │ │• Engine    │ │• Manager      │
 │  (API)   │ │• Wechat   │ │  (关键词   │ │  (动态创建    │
 │• Flomo   │ │• Zhihu    │ │   匹配)    │ │   层级体系    │
 │  (HTML)  │ │• Images   │ │• Writer    │ │   合并建议)   │
 └────┬─────┘ └─────┬─────┘ │  (Obsidian)│ └───────────────┘
      │              │       └──────┬─────┘
      │              │              │
      ▼              ▼              ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │                        Formatters (Obsidian)                         │
 │  Frontmatter · 层级标签 · WikiLinks 双向链接 · 模板注册表             │
 └──────────────────────────────┬───────────────────────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │                     data/ (本地 Markdown 文件)                       │
 │                                                                      │
 │  context/                          raw/                              │
 │  ├── __created/   (原创笔记)        ├── feishu/  (飞书 JSON)          │
 │  │   └── {topic}/                  ├── flomo/   (Flomo JSON)         │
 │  └── __collected/ (收集文章)        ├── collect/ (网页备份)            │
 │      └── {site}/{topic}/           ├── generated/(AI 生成)            │
 │                                    └── topics.json (动态主题)         │
 └──────────────────────────────────────────────────────────────────────┘
                                │
                           100% 兼容
                                ▼
                    ┌──────────────────────┐
                    │    Obsidian Vault    │
                    │   (可视化浏览/编辑)   │
                    └──────────────────────┘

## 核心设计决策
┌─────────────────────────────────────────────────────────┐
│                   设计哲学                                │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  1. 无向量库  ← Claude 200K window 就是你的搜索引擎      │
│                                                         │
│  2. 本地优先  ← 所有数据是 .md 文件, 你永远拥有数据       │
│                                                         │
│  3. 身份分离  ← __created/ (我写的)                      │
│               ← __collected/ (我收集的)                  │
│               → 绝不混淆来源                             │
│                                                         │
│  4. 动态演进  ← 主题不是写死的配置                       │
│               ← 系统会自动发现、创建、建议合并             │
│                                                         │
│  5. 延迟导入  ← trafilatura/bs4/httpx 按需加载           │
│               ← 核心功能零额外依赖                       │
│                                                         │
│  6. MCP 原生  ← 12 个 Tool 暴露给 Claude Code            │
│               ← 在对话中自然调用, 无需切换                │
│                                                         │
└─────────────────────────────────────────────────────────┘

## skill扩展
skills/
├── ship-learn-next/     SHIP → LEARN → NEXT 实践闭环
│   ├── planner.py       创建学习计划
│   ├── tracker.py       跟踪迭代执行
│   └── exporter.py      导出 PPT 分享
│
└── huashu-slides/       花述 PPT — 内容视觉化
    ├── create_slides.py  生成幻灯片
    ├── generate_image.py 图片生成
    └── html2pptx.js      HTML → PPTX
    (10 种艺术风格: snoopy, manga, ukiyo-e, dunhuang...)
