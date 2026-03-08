"""MCP 查询工具 - get_context, query_context, search_recent."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from mind.mcp.state import AppState


def register(mcp: FastMCP) -> None:
    """注册查询相关的 MCP 工具."""

    @mcp.tool()
    async def get_context(topic: str | None = None) -> str:
        """获取指定主题的 Context 内容，用于回答相关问题.

        Args:
            topic: 主题 key（如 'personal', 'writing', 'tasks'），不传则返回所有主题

        Returns:
            Context 内容的 Markdown 文本
        """
        try:
            config = AppState.config()
            context_dir = Path(config.sync.context_dir)

            if not context_dir.exists():
                return "Context 目录不存在。请先运行 sync_data 进行同步。"

            if topic:
                return _read_topic_content(context_dir, topic)

            return _read_all_topics_summary(context_dir)

        except Exception as e:
            return f"获取 Context 失败: {type(e).__name__}: {e}"

    @mcp.tool()
    async def query_context(query: str, topics: list[str] | None = None) -> str:
        """跨主题搜索相关内容，返回匹配的记录.

        Args:
            query: 搜索关键词
            topics: 限定搜索的主题列表，不传则搜索所有主题

        Returns:
            匹配的记录列表
        """
        try:
            config = AppState.config()
            context_dir = Path(config.sync.context_dir)

            if not context_dir.exists():
                return "Context 目录不存在。请先运行 sync_data 进行同步。"

            search_dirs = _build_search_dirs(context_dir, topics)
            matches: list[tuple[str, str, float]] = []
            query_lower = query.lower()

            for search_dir in search_dirs:
                if not search_dir.exists():
                    continue

                for file in search_dir.rglob("*.md"):
                    try:
                        with open(file, "r", encoding="utf-8") as f:
                            content = f.read()

                        if query_lower in content.lower():
                            paragraphs = content.split("\n## ")
                            for para in paragraphs:
                                if query_lower in para.lower():
                                    score = para.lower().count(query_lower)
                                    topic_name = file.parent.name
                                    text = "## " + para if not para.startswith("## ") else para
                                    matches.append((topic_name, text, score))
                    except Exception:
                        continue

            if not matches:
                return f'未找到与 "{query}" 相关的内容。'

            matches.sort(key=lambda x: x[2], reverse=True)

            lines = [f"## 搜索: '{query}'", f"**找到 {len(matches)} 条匹配**", ""]
            for topic_name, content, _ in matches[:10]:
                lines.append(f"### 来自: {topic_name}")
                lines.append(content[:500] + "..." if len(content) > 500 else content)
                lines.append("")
                lines.append("---")
                lines.append("")

            return "\n".join(lines)

        except Exception as e:
            return f"搜索失败: {type(e).__name__}: {e}"

    @mcp.tool()
    async def search_recent(days: int = 7, topic: str | None = None) -> str:
        """搜索最近 N 天的内容，返回按时间排序的记录.

        Args:
            days: 搜索最近多少天的内容，默认 7 天
            topic: 限定搜索的主题，不传则搜索所有主题

        Returns:
            匹配的记录列表，按时间倒序排列
        """
        try:
            config = AppState.config()
            context_dir = Path(config.sync.context_dir)

            if not context_dir.exists():
                return "Context 目录不存在。请先运行 sync_data 进行同步。"

            cutoff_date = datetime.now() - timedelta(days=days)

            if topic:
                search_dirs = [
                    context_dir / "__created" / topic,
                    context_dir / "__collected" / topic,
                    context_dir / topic,
                ]
            else:
                search_dirs = [
                    context_dir / "__created",
                    context_dir / "__collected",
                    context_dir,
                ]

            matches: list[tuple[str, str, datetime]] = []

            for search_dir in search_dirs:
                if not search_dir.exists():
                    continue

                for file in search_dir.rglob("*.md"):
                    try:
                        mtime = datetime.fromtimestamp(file.stat().st_mtime)
                        if mtime < cutoff_date:
                            continue

                        with open(file, "r", encoding="utf-8") as f:
                            content = f.read()

                        file_date = _parse_frontmatter_date(content, fallback=mtime)

                        if file_date >= cutoff_date:
                            topic_name = file.parent.name
                            matches.append((topic_name, content, file_date))
                    except Exception:
                        continue

            if not matches:
                return f"最近 {days} 天内没有新内容。"

            matches.sort(key=lambda x: x[2], reverse=True)

            lines = [f"## 最近 {days} 天的内容", f"**找到 {len(matches)} 条记录**", ""]
            for topic_key, content, date in matches[:20]:
                lines.append(f"### {topic_key} ({date.strftime('%Y-%m-%d')})")
                preview = content[:800] + "..." if len(content) > 800 else content
                lines.append(preview)
                lines.append("")
                lines.append("---")
                lines.append("")

            return "\n".join(lines)

        except Exception as e:
            return f"搜索失败: {type(e).__name__}: {e}"


# ── 辅助函数 ──


def _build_search_dirs(context_dir: Path, topics: list[str] | None) -> list[Path]:
    """构建搜索目录列表."""
    if topics:
        dirs: list[Path] = []
        for t in topics:
            dirs.extend([
                context_dir / "__created" / t,
                context_dir / "__collected" / t,
                context_dir / t,
            ])
        return dirs
    return [
        context_dir / "__created",
        context_dir / "__collected",
        context_dir,
    ]


def _read_topic_content(context_dir: Path, topic: str) -> str:
    """读取指定主题的最新内容."""
    search_paths = [
        context_dir / "__created" / topic,
        context_dir / "__collected" / topic,
        context_dir / topic,
    ]

    for topic_dir in search_paths:
        if topic_dir.exists():
            files = sorted(topic_dir.glob("*.md"), reverse=True)
            if files:
                with open(files[0], "r", encoding="utf-8") as f:
                    return f.read()

    return f"主题 '{topic}' 暂无内容。"


def _read_all_topics_summary(context_dir: Path) -> str:
    """读取所有主题的摘要."""
    lines = ["## Context 总览", ""]

    created_dir = context_dir / "__created"
    if created_dir.exists():
        lines.append("### 原生内容 (__created)")
        lines.append("")
        for topic_dir in created_dir.iterdir():
            if topic_dir.is_dir():
                files = list(topic_dir.glob("*.md"))
                if files:
                    latest = max(files, key=lambda f: f.stat().st_mtime)
                    with open(latest, "r", encoding="utf-8") as f:
                        content = f.read()
                        preview = "\n".join(content.split("\n")[:5])
                        lines.append(f"**{topic_dir.name}** ({len(files)} 个文件)")
                        lines.append(preview[:200] + "...")
                        lines.append("")

    collected_dir = context_dir / "__collected"
    if collected_dir.exists():
        lines.append("### 收集内容 (__collected)")
        lines.append("")
        total_files = 0
        for source_dir in collected_dir.iterdir():
            if source_dir.is_dir():
                count = len(list(source_dir.rglob("*.md")))
                total_files += count
                lines.append(f"- {source_dir.name}: {count} 个文件")
        lines.append(f"**总计**: {total_files} 个文件")
        lines.append("")

    if len(lines) <= 3:
        return "暂无 Context 内容。请先运行 sync_data 或 collect_content。"

    return "\n".join(lines)


def _parse_frontmatter_date(content: str, fallback: datetime) -> datetime:
    """从 frontmatter 解析创建日期，失败则返回 fallback."""
    for line in content.split("\n")[:30]:
        if line.startswith("created:"):
            try:
                date_str = line.split(":", 1)[1].strip().strip('"')
                return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
            except (ValueError, IndexError):
                pass
    return fallback
