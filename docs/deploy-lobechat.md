# 龙虾 + LLM Wiki Collector 部署指南

## 架构

```
📱 手机发链接给龙虾
       │
       ▼
🦞 龙虾 (LobeChat/OpenClaw)
   识别到 URL → 调用 MCP Tool: collect_url
       │
       ▼
🔧 llm-wiki-collector MCP Server (本项目)
   ├── Playwright 打开浏览器渲染页面
   ├── 提取正文/标题/作者/图片
   └── 写入 raw/<domain>/articles/
       │
       ▼
☁️ 坚果云同步 raw/ 目录
       │
       ▼
⏰ 本地定时任务 ingest → wiki/
```

---

## 一、龙虾机器上部署步骤

### 1. 克隆项目

```bash
cd /opt
git clone <你的仓库地址> obsidian_assistant
cd obsidian_assistant
```

### 2. 安装 uv + 依赖

```bash
# 安装 uv
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc  # 或 source ~/.zshrc

# 安装项目依赖
uv sync
```

### 3. 安装 Playwright 浏览器

```bash
# 安装 Chromium（headless 浏览器）
uv run playwright install chromium

# 安装系统依赖（Linux 必须）
uv run playwright install-deps chromium
```

> 如果是 Debian/Ubuntu，上面命令会自动安装 libglib、libnss3 等依赖。
> 如果是 Alpine/其他系统，参考 https://playwright.dev/python/docs/intro#system-requirements

### 4. 修改配置

```bash
cp config.yaml config.yaml.bak
vim config.yaml
```

修改 `wiki_path` 为龙虾机器上**坚果云同步目录**的路径：

```yaml
# config.yaml
wiki_path: "/home/user/nutstore/my-wiki"  # ← 改为坚果云同步的目录

domains:
  tech:
    name: "技术学习"
    description: "编程、架构、工具链"
  work:
    name: "工作"
    description: "项目管理、方案设计"
  life:
    name: "生活"
    description: "阅读、健身、旅行、个人思考"
```

### 5. 测试 MCP Server 能否启动

```bash
cd /opt/obsidian_assistant
uv run python -c "from mind.mcp import register_all_tools; print('OK')"
```

### 6. 测试 Playwright 能否工作

```bash
uv run python -c "
import asyncio
from playwright.async_api import async_playwright

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto('https://example.com')
        title = await page.title()
        print(f'✅ Playwright OK, 页面标题: {title}')
        await browser.close()

asyncio.run(test())
"
```

---

## 二、龙虾配置 MCP Server

在龙虾的 MCP 配置中添加（路径根据实际情况调整）：

```json
{
  "mcpServers": {
    "llm-wiki-collector": {
      "command": "/opt/obsidian_assistant/.venv/bin/python",
      "args": ["/opt/obsidian_assistant/server.py"],
      "env": {
        "HOME": "/home/user"
      }
    }
  }
}
```

或者如果龙虾支持 `cwd`：

```json
{
  "mcpServers": {
    "llm-wiki-collector": {
      "command": "uv",
      "args": ["run", "python", "server.py"],
      "cwd": "/opt/obsidian_assistant"
    }
  }
}
```

---

## 三、龙虾的使用方式

配置完成后，你可以在手机上给龙虾发消息：

```
收集这篇文章: https://arxiv.org/html/2005.11401
```

或：

```
把这个链接收集到 tech 域: https://mp.weixin.qq.com/s/xxxxx
```

龙虾会：
1. 识别到是收集请求
2. 调用 `collect_url(url="...", domain="tech")`
3. Playwright 渲染页面 → 提取内容 → 存入 `raw/tech/articles/`
4. 返回收集结果

---

## 四、可用的 MCP 工具

| 工具 | 用途 | 场景 |
|------|------|------|
| `collect_url` | 只传 URL，自动渲染+提取+存储 | **手机发链接（主要用这个）** |
| `collect_content` | 传 URL + HTML，直接提取 | 浏览器扩展已抓取 HTML 时 |
| `list_domains` | 列出所有可用域 | 查看有哪些域 |
| `collect_from_clip` | 从浏览器扩展暂存队列收集 | 配合 http_server 使用 |
| `list_clips` | 列出暂存队列 | 查看待处理 |

---

## 五、坚果云同步配置

确保龙虾机器上的 `wiki_path` 目录被坚果云同步：

```
龙虾机器:  /home/user/nutstore/my-wiki/raw/  ← MCP 写入
    │
    │ (坚果云自动同步)
    ▼
本地电脑:  ~/nutstore/my-wiki/raw/           ← 本地可见
```

坚果云 Linux 客户端安装：
```bash
# Debian/Ubuntu
wget https://www.jianguoyun.com/static/exe/installer/nutstore_linux_dist_x64.tar.gz
tar -xzf nutstore_linux_dist_x64.tar.gz
./bin/install_nutstore.sh
```

或者用 WebDAV 挂载：
```bash
# 安装 davfs2
sudo apt install davfs2

# 挂载坚果云 WebDAV
sudo mount -t davfs https://dav.jianguoyun.com/dav/ /home/user/nutstore/
```

---

## 六、定时 Ingest（本地 CodeBuddy 自动化）

在你本地电脑的 CodeBuddy 中设置自动化任务：

- **名称**: Wiki 自动 Ingest
- **工作空间**: `~/nutstore/my-wiki`（坚果云同步后的本地路径）
- **频率**: 每天 09:00
- **提示词**:

```
先读取 wiki/hot.md 和 AGENT.md 了解当前状态。

然后扫描 raw/ 目录下所有 .md 文件，找出 frontmatter 中 tags: [unprocessed] 的文件。

如果没有新文件，简要报告"今日无新资料"并更新 wiki/hot.md，然后结束。

如果有新文件，按照 AGENT-workflows.md 中的 Ingest 流程逐篇处理：
1. 读取全文，判定所属域（如在 _inbox 则移动到正确域）
2. 创建 source 摘要页
3. 更新或创建相关的 concept 和 entity 页面
4. 检查矛盾，更新交叉引用
5. 更新 wiki/index.md 和 wiki/log.md
6. 将原文 tags 从 [unprocessed] 改为 [done]

全部完成后更新 wiki/hot.md。
```

---

## 七、常见问题

### Playwright 启动报错缺少依赖

```bash
# 安装所有系统依赖
uv run playwright install-deps
```

### 微信公众号页面获取不到内容

微信公众号有反爬机制，可能需要注入 Cookie：
- 在浏览器登录微信读书/公众号后，导出 Cookie
- 在 Playwright 中注入（后续可以做成配置项）

### 页面加载太慢

调大 `wait_seconds` 参数：
```
collect_url(url="...", wait_seconds=10)
```
