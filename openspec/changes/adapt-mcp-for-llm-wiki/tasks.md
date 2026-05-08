# Tasks: MCP → LLM Wiki 收集层适配

## Task 1: 精简 MCP 注册入口 + 删除无用模块 ✅
- [x] 删除 `src/mind/mcp/tools_query.py`
- [x] 删除 `src/mind/mcp/tools_topic.py`
- [x] 删除 `src/mind/router/engine.py`
- [x] 删除 `src/mind/router/writer.py`
- [x] 删除 `src/mind/router/__init__.py`
- [x] 删除 `src/mind/formatters/obsidian.py`
- [x] 删除 `src/mind/formatters/template/article.py`
- [x] 删除 `src/mind/formatters/template/base.py`
- [x] 删除 `src/mind/formatters/template/__init__.py`
- [x] 删除 `src/mind/formatters/__init__.py`
- [x] 删除 `src/mind/topic/manager.py`
- [x] 删除 `src/mind/topic/__init__.py`
- [x] 删除 `src/mind/collects/base.py`
- [x] 删除 `src/mind/collects/__init__.py`
- [x] 更新 `src/mind/mcp/__init__.py` — 只注册 content 工具
- [x] 简化 `src/mind/mcp/state.py` — 去掉 TopicManager
- [x] 更新 `src/mind/config/__init__.py` — 导出新类型

## Task 2: 重写配置系统 ✅
- [x] 重写 `config.yaml` — 域配置 + wiki_path
- [x] 重写 `src/mind/config/setting.py` — 简化为 Config（wiki_path + domains）

## Task 3: 重写 collect_content 工具 ✅
- [x] 重写 `src/mind/mcp/tools_content.py`:
  - `collect_content(url, html, domain?, download_images?)` — 提取 + 存 raw/
  - `list_domains()` — 列出已配置的域
- [x] 输出 frontmatter 对齐 LLM Wiki Web Clipper 格式
- [x] 未指定 domain 时存入 `raw/_inbox/articles/`
- [x] 图片下载路径改为 `raw/<domain>/assets/`

## Task 4: 更新 AGENT-workflows.md — 增加域自动创建规则 ✅
- [x] 在 Ingest 流程 Step 2（判域）后增加域创建子流程（§1.1）
- [x] 定义新域创建时必须执行的 5 步操作
- [x] 增加 _inbox 处理规则（§1.2）
- [x] 增加自动化 Ingest 规则（§1.3）
- [x] 增加 `tags: [unprocessed] → [done]` 标记机制（Step 6）

## Task 5: 清理项目配置 + README ✅
- [x] 更新 `server.py` — 新定位描述
- [x] 更新 `README.md` — 反映新架构
- [x] 清理空目录
