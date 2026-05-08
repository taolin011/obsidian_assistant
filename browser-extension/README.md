# LLM Wiki Clipper - 浏览器扩展

一键抓取网页 HTML，交给 MCP 工具处理。支持知乎、微信公众号等任何需要登录的网站。

## 架构

```
Chrome 扩展          HTTP 中转服务          MCP Server (IDE)
─────────────       ──────────────       ─────────────────
抓取完整 HTML  ──>  POST /clip 暂存  <── collect_from_clip 读取
(浏览器中运行)      (127.0.0.1:19200)     提取 + 分类 + 写入知识库
```

**核心原则**：扩展只负责抓 HTML，MCP 工具负责所有业务逻辑（提取、选域、写入）。

## MCP 工具

| 工具 | 说明 |
|------|------|
| `collect_content` | 直接传入 URL + HTML 收集（原有） |
| `collect_from_clip` | 从扩展暂存队列读取最新页面并收集 |
| `list_clips` | 列出暂存队列中待处理的页面 |
| `list_domains` | 列出可用知识域 |

## 使用流程

### 1. 启动 HTTP 中转服务

```bash
cd /Users/tolntao/Documents/workspace/obsidian_assistant
uv run python http_server.py
```

### 2. 安装 Chrome 扩展

1. `chrome://extensions/` → 开发者模式
2. 「加载已解压的扩展程序」→ 选 `browser-extension/`

### 3. 收集文章

1. 在浏览器中打开文章（知乎、微信等）
2. 点击扩展图标 →「抓取并暂存」
3. 回到 IDE，对 AI 说：

```
收集最近抓取的页面到 tech 域
```

AI 会调用 `collect_from_clip(domain="tech")`，由 MCP 完成提取和写入。

## 为什么这样设计？

- **扩展不做业务逻辑**：不选域、不提取、不写文件
- **MCP 是唯一入口**：所有收集操作都经过 MCP，保持一致性
- **HTTP 服务只是桥**：因为 Chrome 扩展无法直接调用 stdio 模式的 MCP
- **AI 决定分类**：你可以让 AI 根据内容自动判断 domain，而不是在扩展里手动选
