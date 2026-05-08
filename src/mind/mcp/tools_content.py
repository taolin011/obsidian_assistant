"""MCP 收集工具 — collect_content, list_domains."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP

from mind.mcp.state import AppState


def register(mcp: FastMCP) -> None:
    """注册收集相关的 MCP 工具."""

    @mcp.tool()
    async def collect_content(
        url: str,
        html: str,
        domain: str | None = None,
        download_images: bool = True,
    ) -> str:
        """收集网页内容到知识库 raw/ 目录.

        提取网页完整正文、元数据和图片，存入 raw/<domain>/articles/。
        后续由 LLM Ingest 工作流将 raw/ 内容提炼到 wiki/。

        Args:
            url: 网页 URL
            html: 网页 HTML 内容
            domain: 目标域（如 'tech', 'work', 'life'）。不传则存入 _inbox 待分类
            download_images: 是否下载图片到本地（默认 True）

        Returns:
            处理结果摘要
        """
        try:
            from mind.extractors import ImageHandler, WebExtractor
            from mind.extractors.sites import WechatExtractor, ZhihuExtractor

            config = AppState.config()
            raw_dir = config.raw_dir

            # 1. 选择提取器并提取内容
            extractor = _select_extractor(url)
            extracted = await extractor.extract(url, html)

            # 2. 确定域
            final_domain = domain if domain and config.domain_exists(domain) else "_inbox"

            # 3. 处理图片
            image_infos: list[dict[str, str]] = []
            processed_content = extracted.content

            if download_images and extracted.images:
                assets_dir = raw_dir / final_domain / "assets"
                image_handler = ImageHandler(assets_dir=assets_dir)
                processed_content, image_infos = await image_handler.process_content(
                    extracted.content, source_url=url
                )

            # 4. 生成 frontmatter + 内容
            now = datetime.now()
            frontmatter = _build_frontmatter(
                title=extracted.title,
                url=url,
                author=extracted.author,
                published=extracted.publish_date,
                clipped=now.strftime("%Y-%m-%d"),
                domain=final_domain if final_domain != "_inbox" else "",
                site_type=extracted.site_type,
                word_count=extracted.word_count,
            )

            full_content = f"{frontmatter}\n\n# {extracted.title}\n\n{processed_content}"

            # 5. 保存到 raw/<domain>/articles/
            articles_dir = raw_dir / final_domain / "articles"
            articles_dir.mkdir(parents=True, exist_ok=True)

            safe_title = _safe_filename(extracted.title, max_len=50)
            filename = f"{safe_title}_{now.strftime('%Y%m%d')}.md"
            filepath = articles_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(full_content)

            image_msg = f"\n🖼️ 图片: 已下载 {len(image_infos)} 张" if image_infos else ""
            domain_msg = f"{final_domain}" if final_domain != "_inbox" else "_inbox (待分类，ingest 时由 LLM 判定)"

            return f"""✅ 内容已收集到 raw/

📄 标题: {extracted.title}
👤 作者: {extracted.author or '未知'}
🏠 来源: {extracted.site_name or extracted.site_type}
📅 发布: {extracted.publish_date or '未知'}
📊 字数: {extracted.word_count}
🏷️ 域: {domain_msg}{image_msg}

💾 文件: {filepath}

📌 状态: tags: [unprocessed] — 等待 ingest 处理
"""

        except ImportError as e:
            return f"""⚠️ 内容提取功能需要额外依赖

缺少: {e}

请安装依赖:
uv add trafilatura beautifulsoup4
"""
        except Exception as e:
            return f"❌ 收集失败: {type(e).__name__}: {e}"

    @mcp.tool()
    async def list_domains() -> str:
        """列出所有已配置的知识域.

        Returns:
            域列表及描述
        """
        config = AppState.config()

        if not config.domains:
            return "未配置任何域。请在 config.yaml 中添加 domains 配置。"

        lines = ["## 可用域", ""]
        lines.append("| ID | 名称 | 描述 |")
        lines.append("|-----|------|------|")

        for key, domain in config.domains.items():
            lines.append(f"| `{key}` | {domain.name} | {domain.description} |")

        lines.append("")
        lines.append(f"**知识库路径**: `{config.wiki_path}`")
        lines.append("")
        lines.append("💡 收集时未指定 domain 的内容会存入 `raw/_inbox/articles/`，等待 ingest 时分类。")

        return "\n".join(lines)

    @mcp.tool()
    async def collect_url(
        url: str,
        domain: str | None = None,
        download_images: bool = True,
        wait_seconds: int = 3,
    ) -> str:
        """通过 URL 自动收集网页内容.

        策略：优先用 httpx 轻量获取，如果内容不完整或无法获取，
        自动 fallback 到 Playwright 浏览器渲染。

        Args:
            url: 网页 URL
            domain: 目标域（如 'tech', 'work', 'life'）。不传则存入 _inbox 待分类
            download_images: 是否下载图片到本地（默认 True）
            wait_seconds: Playwright 渲染等待时间（秒），仅 fallback 时使用

        Returns:
            处理结果摘要
        """
        import httpx

        fetch_method = "httpx"
        html = ""

        # ── 第一步：尝试 httpx 轻量获取 ──
        try:
            async with httpx.AsyncClient(
                timeout=20,
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                },
            ) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    html = resp.text
        except Exception:
            html = ""

        # ── 第二步：判断内容是否足够 ──
        need_browser = _need_browser_render(url, html)

        # ── 第三步：必要时 fallback 到 Playwright ──
        if need_browser:
            fetch_method = "playwright"
            try:
                from playwright.async_api import async_playwright
            except ImportError:
                if not html:
                    return """⚠️ httpx 获取失败且 Playwright 未安装:

```bash
uv add playwright
playwright install chromium
```
"""
                # httpx 有部分内容，继续用它
                pass
            else:
                try:
                    async with async_playwright() as p:
                        browser = await p.chromium.launch(headless=True)
                        context = await browser.new_context(
                            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                            viewport={"width": 1280, "height": 900},
                        )
                        page = await context.new_page()
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await page.wait_for_timeout(wait_seconds * 1000)
                        html = await page.content()
                        await browser.close()
                except Exception as e:
                    if not html:
                        return f"❌ 页面获取失败 (httpx + Playwright 均失败): {type(e).__name__}: {e}\n\nURL: {url}"
                    # Playwright 失败但 httpx 有内容，继续用 httpx 的
                    fetch_method = "httpx (playwright fallback failed)"

        if not html:
            return f"❌ 获取页面内容为空: {url}"

        # ── 第四步：调用 collect_content 核心逻辑 ──
        result = await collect_content(
            url=url,
            html=html,
            domain=domain,
            download_images=download_images,
        )

        return f"{result}\n🔧 获取方式: {fetch_method}"

    @mcp.tool()
    async def collect_from_clip(
        domain: str | None = None,
        download_images: bool = True,
    ) -> str:
        """从浏览器扩展暂存队列中收集最近一次抓取的网页.

        浏览器扩展会将页面 HTML 暂存到知识库 raw/.clip_queue/ 目录。
        本工具读取暂存内容，执行提取并写入知识库。

        使用前提:
        1. http_server.py 已启动 (uv run python http_server.py)
        2. 用户已在浏览器中通过扩展抓取了页面

        Args:
            domain: 目标域（如 'tech', 'work', 'life'）。不传则存入 _inbox 待分类
            download_images: 是否下载图片到本地（默认 True）

        Returns:
            处理结果摘要
        """
        import json

        config = AppState.config()
        clip_dir = Path(config.wiki_path) / "raw" / ".clip_queue"
        latest_file = clip_dir / "latest.json"

        if not latest_file.exists():
            return "📭 暂存队列为空，没有待处理的页面。\n\n请先在浏览器中使用扩展抓取页面。"

        try:
            clip_data = json.loads(latest_file.read_text(encoding="utf-8"))
        except Exception as e:
            return f"❌ 读取 clip 失败: {e}"

        url = clip_data["url"]
        html = clip_data["html"]

        # 调用 collect_content 的核心逻辑
        result = await collect_content(
            url=url,
            html=html,
            domain=domain,
            download_images=download_images,
        )

        # 处理成功后，清除 latest
        try:
            latest_file.unlink()
        except Exception:
            pass

        return result

    @mcp.tool()
    async def list_clips() -> str:
        """列出浏览器扩展暂存队列中的所有待处理页面.

        Returns:
            暂存列表
        """
        import json

        config = AppState.config()
        clip_dir = Path(config.wiki_path) / "raw" / ".clip_queue"

        if not clip_dir.exists():
            return "📭 暂存队列为空。"

        clips = []
        for f in sorted(clip_dir.glob("clip_*.json"), reverse=True):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                clips.append({
                    "id": f.stem,
                    "url": data["url"],
                    "title": data.get("title", ""),
                    "size_kb": len(data["html"]) / 1024,
                })
            except Exception:
                continue

        if not clips:
            return "📭 暂存队列为空。"

        lines = ["## 待处理的抓取页面", ""]
        lines.append("| # | 标题 | URL | 大小 |")
        lines.append("|---|------|-----|------|")

        for i, clip in enumerate(clips[:20], 1):
            title = clip["title"][:30] + "..." if len(clip["title"]) > 30 else clip["title"]
            url_short = clip["url"][:50] + "..." if len(clip["url"]) > 50 else clip["url"]
            lines.append(f"| {i} | {title} | {url_short} | {clip['size_kb']:.0f} KB |")

        lines.append("")
        lines.append("💡 使用 `collect_from_clip` 工具处理最新的一条。")

        return "\n".join(lines)


# ── 辅助函数 ──


def _need_browser_render(url: str, html: str) -> bool:
    """判断是否需要浏览器渲染.

    以下情况需要 fallback 到 Playwright:
    1. httpx 完全获取失败（html 为空）
    2. 响应内容太短（可能是反爬/重定向页）
    3. 已知需要 JS 渲染的站点
    4. HTML 中几乎没有正文内容（SPA 框架页面）
    """
    import re

    # 完全没有内容
    if not html or len(html) < 500:
        return True

    netloc = urlparse(url).netloc.lower()

    # 已知需要浏览器渲染的站点
    browser_required_sites = [
        "mp.weixin.qq.com",  # 微信公众号
        "zhihu.com",         # 知乎（部分页面需要登录态）
        "juejin.cn",         # 掘金 SPA
        "notion.so",         # Notion
        "medium.com",        # Medium（可能有墙）
    ]
    for site in browser_required_sites:
        if site in netloc:
            return True

    # 提取 body 中的纯文本长度
    body_text_len = 0
    body_start = html.lower().find("<body")
    body_end = html.lower().find("</body>")
    if body_start > 0 and body_end > body_start:
        body_content = html[body_start:body_end]
        # 去掉 script/style 标签内容
        body_clean = re.sub(r"<script[^>]*>.*?</script>", "", body_content, flags=re.S | re.I)
        body_clean = re.sub(r"<style[^>]*>.*?</style>", "", body_clean, flags=re.S | re.I)
        # 去掉所有 HTML 标签
        text_only = re.sub(r"<[^>]+>", "", body_clean)
        text_only = re.sub(r"\s+", " ", text_only).strip()
        body_text_len = len(text_only)

    # body 文本内容少于 200 字 → 可能是空壳页面
    if body_text_len < 200:
        return True

    # 检测 SPA 框架空壳（仅在 body 文本少时才判定需要浏览器）
    # 如果 body 已有足够文本，说明服务端已经渲染了，不需要浏览器
    if body_text_len < 500:
        spa_indicators = [
            '<div id="app"></div>',
            '<div id="root"></div>',
            '<div id="__next"></div>',
            "window.__NUXT__",
            "window.__INITIAL_STATE__",
        ]
        for indicator in spa_indicators:
            if indicator in html:
                return True

    return False


def _select_extractor(url: str):
    """根据 URL 选择合适的提取器."""
    from mind.extractors import WebExtractor
    from mind.extractors.sites import WechatExtractor, ZhihuExtractor

    domain = urlparse(url).netloc.lower()

    if "mp.weixin.qq.com" in domain or "weixin.qq.com" in domain:
        return WechatExtractor()
    elif "zhihu.com" in domain:
        return ZhihuExtractor()
    else:
        return WebExtractor()


def _build_frontmatter(
    title: str,
    url: str,
    author: str,
    published: str,
    clipped: str,
    domain: str,
    site_type: str,
    word_count: int,
) -> str:
    """生成 LLM Wiki 兼容的 YAML frontmatter."""
    lines = [
        "---",
        "type: raw-article",
        f'title: "{_escape_yaml(title)}"',
        f'url: "{url}"',
        f'author: "{_escape_yaml(author)}"',
        f'published: "{published}"',
        f"clipped: {clipped}",
        f'domain: "{domain}"',
        f"site_type: {site_type}",
        f"word_count: {word_count}",
        "tags: [unprocessed]",
        "---",
    ]
    return "\n".join(lines)


def _escape_yaml(text: str) -> str:
    """转义 YAML 字符串中的特殊字符."""
    return text.replace('"', '\\"').replace("\n", " ")


def _safe_filename(title: str, max_len: int = 50) -> str:
    """将标题转为安全的文件名."""
    return "".join(c if c.isalnum() or c in "_-" else "_" for c in title)[:max_len]
