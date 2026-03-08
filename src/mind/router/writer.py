"""Context 文件写入器 - 负责将路由后的数据写入 Obsidian 格式文件."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from mind.config.setting import Config
from mind.formatters.obsidian import ObsidianFormatter
from mind.topic.manager import TopicManager


class ContextWriter:
    """Context 文件写入器 - 将路由后的数据格式化并写入 Obsidian 格式文件.

    职责：
    - 格式化记录为 Obsidian 格式
    - 写入文件到对应目录（__created / __collected）
    - 维护主题内容计数
    """

    def __init__(self, config: Config, topic_manager: TopicManager) -> None:
        self.config = config
        self.topic_manager = topic_manager
        self.topics = topic_manager.get_all_topics()
        self.formatter = ObsidianFormatter()

    def write_obsidian_files(
        self,
        routed_data: dict[str, list[dict[str, Any]]],
        output_dir: Path,
        content_type: str = "created",
    ) -> list[Path]:
        """将路由后的数据写入 Obsidian 格式的文件.

        Args:
            routed_data: 路由后的数据
            output_dir: 输出目录
            content_type: 内容类型 (created/collected)

        Returns:
            写入的文件路径列表
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        written_files: list[Path] = []

        for topic_key, records in routed_data.items():
            if not records:
                continue

            # 确定目录结构
            if content_type == "created":
                target_dir = output_dir / "__created" / topic_key
            else:
                target_dir = output_dir / "__collected" / topic_key

            target_dir.mkdir(parents=True, exist_ok=True)

            # 生成 Obsidian 格式内容
            content = self._generate_obsidian_file(topic_key, records, content_type)
            if not content:
                continue

            # 文件名：topic_key_YYYYMMDD.md
            filename = f"{topic_key}_{datetime.now().strftime('%Y%m%d')}.md"
            filepath = target_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

            written_files.append(filepath)

            # 更新主题内容计数
            self.topic_manager.increment_content_count(topic_key)

        return written_files

    # ---- 内部格式化方法 ----

    def _generate_obsidian_file(
        self,
        topic_key: str,
        records: list[dict[str, Any]],
        content_type: str = "created",
    ) -> str:
        """生成 Obsidian 兼容格式的主题文件."""
        topic = self.topics.get(topic_key)
        if not topic:
            return ""

        lines: list[str] = []

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        frontmatter_lines = [
            "---",
            f'created: "{now}"',
            f'modified: "{now}"',
            f'tags: ["index", "{topic_key}", "{content_type}"]',
            f"source-type: {content_type}",
            "source: system",
            "status: processed",
            "---",
            "",
            f"# {topic.name}",
            "",
            f"> {topic.description}",
            "",
            f"**记录数**: {len(records)}",
            "",
            "## 目录",
            "",
        ]
        lines.extend(frontmatter_lines)

        # 按时间排序
        sorted_records = sorted(
            records,
            key=lambda x: x.get("created_time", ""),
            reverse=True,
        )

        # 生成目录
        for record in sorted_records:
            title = record.get("title", "无标题")
            date = str(record.get("created_time", ""))[:10]
            safe_title = title.replace("[", "").replace("]", "")
            lines.append(f"- [[{safe_title}]] ({date})")

        lines.append("")
        lines.append("---")
        lines.append("")

        # 添加每条记录的 Obsidian 格式内容
        lines.append("## 内容")
        lines.append("")

        for record in sorted_records:
            formatted = self.formatter.format_note(
                title=record.get("title", "无标题"),
                content=record.get("content", ""),
                topic=record.get("topic", "reflection"),
                source_type=content_type,
                source=record.get("source", "mcp"),
                url=record.get("url", ""),
                author=record.get("author", ""),
                tags=record.get("tags", []),
                summary=record.get("summary", ""),
            )
            lines.append(formatted)
            lines.append("")
            lines.append("---")
            lines.append("")

        return "\n".join(lines)
