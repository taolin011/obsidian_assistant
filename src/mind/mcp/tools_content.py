"""MCP 内容工具 - collect_content, add_note."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP
from mind.extractors.sites.base import BaseExtractor
from mind.mcp.state import AppState
from mind.topic.manager import TopicManager


def register(mcp: FastMCP) -> None:
    """注册内容收集相关的 MCP 工具."""

    @mcp.tool()
    async def add_note(content: str, topic: str, title: str | None = None) -> str:
        """快速添加笔记到指定主题.

        Args:
            content: 笔记内容
            topic: 主题 key（如 'reflection', 'writing', 'tasks'）
            title: 笔记标题，不传则使用时间戳

        Returns:
            添加结果
        """
        try:
            from mind.formatters.obsidian import ObsidianFormatter

            config = AppState.config()
            context_dir = Path(config.sync.context_dir)
            topic_manager = AppState.topic_manager()

            _ensure_topic(topic_manager, topic)

            formatter = ObsidianFormatter()
            now = datetime.now()
            note_title = title or f"笔记 {now.strftime('%H:%M')}"

            formatted_content = formatter.format_note(
                title=note_title,
                content=content,
                topic=topic,
                source_type="created",
                source="mcp",
            )

            target_dir = context_dir / "__created" / topic
            target_dir.mkdir(parents=True, exist_ok=True)

            safe_title = "".join(c if c.isalnum() or c in "_-" else "_" for c in note_title)
            filename = f"{topic}_{now.strftime('%Y%m%d')}_{safe_title[:20]}.md"
            filepath = target_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(formatted_content)

            topic_manager.increment_content_count(topic)

            return f"✅ 笔记已添加到 '__created/{topic}'\n文件: {filepath}\n格式: Obsidian 兼容"

        except Exception as e:
            return f"添加失败: {type(e).__name__}: {e}"

    @mcp.tool()
    async def collect_content(
        url: str,
        html: str,
        topic: str | None = None,
        download_images: bool = True,
    ) -> str:
        """收集网页内容到知识库（完整内容提取）.

        只需提供 URL 和 HTML，自动完成：
        - 完整正文提取（保留原始内容，不做摘要）
        - 元数据解析（标题、作者、发布时间）
        - 图片本地化（可选）
        - 保存到知识库

        Args:
            url: 网页 URL
            html: 网页 HTML 内容（使用 Playwright 抓取）
            topic: 目标主题（可选，不传则自动推断为 'reading'）
            download_images: 是否下载图片到本地（默认 True）

        Returns:
            处理结果摘要
        """
        try:
            from mind.extractors import ImageHandler, WebExtractor
            from mind.formatters.obsidian import ObsidianFormatter

            config = AppState.config()
            raw_dir = Path(config.sync.raw_dir)
            context_dir = Path(config.sync.context_dir)
            topic_manager = AppState.topic_manager()

            # 1. 选择提取器并提取内容
            extractor = _select_extractor(url)
            extracted = await extractor.extract(url, html)

            # 2. 处理图片
            image_infos: list[dict[str, str]] = []
            processed_content = extracted.content

            if download_images and extracted.images:
                assets_dir = context_dir / "__collected" / "assets" / "images"
                image_handler = ImageHandler(assets_dir=assets_dir)
                processed_content, image_infos = await image_handler.process_content(
                    extracted.content, source_url=url
                )

            # 3. 确定主题
            final_topic = topic or "reading"
            _ensure_topic(topic_manager, final_topic, description_suffix="收藏文章")

            # 4. 格式化 Obsidian 内容
            formatter = ObsidianFormatter()
            obsidian_content = formatter.format_collection(
                title=extracted.title,
                content=processed_content,
                summary="",
                tags=[final_topic, "collected", extracted.site_type],
                topic=final_topic,
                url=url,
                source_type=extracted.site_type,
                author=extracted.author or "",
            )

            # 5. 保存原始内容到 raw/collect/
            now = datetime.now()
            safe_title = _safe_filename(extracted.title, max_len=50)

            collect_dir = raw_dir / "collect"
            collect_dir.mkdir(parents=True, exist_ok=True)
            raw_filename = f"{extracted.site_type}_{now.strftime('%Y%m%d_%H%M%S')}_{safe_title}.md"
            raw_filepath = collect_dir / raw_filename

            with open(raw_filepath, "w", encoding="utf-8") as f:
                f.write(f"# {extracted.title}\n\n**URL**: {url}\n\n{processed_content}")

            # 6. 保存到知识库
            topic_dir = context_dir / "__collected" / extracted.site_type / final_topic
            topic_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{safe_title[:30]}_{now.strftime('%Y%m%d')}.md"
            filepath = topic_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(obsidian_content)

            # 7. 更新计数
            topic_manager.increment_content_count(final_topic)

            image_msg = f"\n🖼️ 图片: 已下载 {len(image_infos)} 张到本地" if image_infos else ""

            return f"""✅ 内容收集完成

📄 标题: {extracted.title}
👤 作者: {extracted.author or '未知'}
🏠 来源: {extracted.site_name or extracted.site_type}
📅 发布: {extracted.publish_date or '未知'}
📊 字数: {extracted.word_count}
🏷️ 类型: {extracted.site_type}
📍 主题: {final_topic}{image_msg}

💾 存储位置:
   - 原始数据: {raw_filepath}
   - 知识库: {filepath}

🔧 提取器: {extractor.name}
"""

        except ImportError as e:
            return f"""⚠️ 内容提取功能需要额外依赖

缺少: {e}

请安装依赖:
pip install trafilatura beautifulsoup4
"""
        except Exception as e:
            return f"❌ 收集失败: {type(e).__name__}: {e}"


# ── 辅助函数 ──


def _ensure_topic(
    topic_manager: TopicManager,
    topic_key: str,
    description_suffix: str = "笔记和想法",
) -> None:
    """确保主题存在，不存在则自动创建."""
    if not topic_manager.topic_exists(topic_key):
        topic_name = topic_key.replace("-", " ").title()
        topic_manager.create_topic(
            key=topic_key,
            name=topic_name,
            description=f"{topic_name}相关的{description_suffix}",
            auto_created=True,
        )


def _select_extractor(url: str) -> BaseExtractor:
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


def _safe_filename(title: str, max_len: int = 50) -> str:
    """将标题转为安全的文件名."""
    return "".join(c if c.isalnum() or c in "_-" else "_" for c in title)[:max_len]
