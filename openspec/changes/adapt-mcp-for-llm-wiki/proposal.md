# Proposal: 适配 MCP 为 LLM Wiki Skill 的收集层

## 背景

当前 MCP（Obsidian Assistant）是一个"收集即入库"的全功能系统，包含收集、格式化、路由、查询、主题管理等能力。新的 LLM Wiki Skill 采用 Karpathy-style 两阶段架构（raw/ 存原料 → ingest 到 wiki/），其中 ingest 由 LLM 直接执行，query 也由 LLM 自主导航 wiki/ 完成。

## 目标

将 MCP 精简为**纯收集层**，只负责从网页提取内容并存入 `raw/<domain>/` 目录，输出格式兼容 LLM Wiki Skill 的 ingest 流程。

## 范围

### 保留（重构）
- `collect_content` — 提取网页内容，存入 `raw/<domain>/articles/`，使用 LLM Wiki 兼容的 frontmatter
- `list_domains` — 列出可用域（替代 list_topics）
- 提取器能力（Web/Wechat/Zhihu）— 保留核心提取逻辑
- 图片本地化 — 下载到 `raw/<domain>/assets/`

### 删除
- `add_note` — 用户直接在 Obsidian 里写笔记即可
- `get_context` / `query_context` / `search_recent` — LLM 读 wiki/ 自行查询更优
- `manage_topic` — 动态域管理由 ingest 流程中 LLM 自主决定
- `ObsidianFormatter` — 收集阶段不做 wiki 格式化
- `RouterEngine` — 不再需要关键词路由（域由用户指定或 LLM 推断）
- `ContextWriter` — 不再写 context/ 目录

### 新增
- `AGENT-workflows.md` 中 Ingest 流程增加**域自动创建规则**
- 收集时 frontmatter 使用 `tags: [unprocessed]` 标记，ingest 后改为 `[done]`

## 非目标
- 不迁移旧数据（用户自行处理）
- 不改变 LLM Wiki Skill 的 init 流程
- 不实现 ingest MCP 工具（ingest 由 LLM + AGENT-workflows 驱动）
