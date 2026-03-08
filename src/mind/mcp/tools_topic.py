"""MCP 主题管理工具 - list_topics, manage_topic."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from mind.mcp.state import AppState


def register(mcp: FastMCP) -> None:
    """注册主题管理相关的 MCP 工具."""

    @mcp.tool()
    async def list_topics() -> str:
        """列出所有可用的 Context 主题及其描述.

        Returns:
            主题列表的 Markdown 格式文本
        """
        try:
            config = AppState.config()
            topic_manager = AppState.topic_manager()
            topics = topic_manager.get_all_topics()

            if not topics:
                return "未配置任何主题。"

            lines = ["## 可用主题", ""]

            if config.context.core_topics:
                lines.append("### 核心主题")
                lines.append("")
                for key, topic in config.context.core_topics.items():
                    lines.append(f"**{topic.name}** (`{key}`)")
                    lines.append(f"> {topic.description}")
                    if topic.keywords:
                        lines.append(f"关键词: {', '.join(topic.keywords[:5])}...")
                    lines.append("")

            if config.context.custom_topics:
                lines.append("### 自定义主题")
                lines.append("")
                for key, topic in config.context.custom_topics.items():
                    lines.append(f"**{topic.name}** (`{key}`)")
                    lines.append(f"> {topic.description}")
                    lines.append("")

            if topic_manager.dynamic_topics:
                lines.append("### 动态主题 (AI 自动创建)")
                lines.append("")
                for key, topic in topic_manager.dynamic_topics.items():
                    if key not in config.context.get_all_topics():
                        lines.append(f"**{topic.name}** (`{key}`)")
                        lines.append(f"> {topic.description}")
                        lines.append(f"内容数: {topic.content_count}")
                        lines.append("")

            return "\n".join(lines)

        except Exception as e:
            return f"获取主题列表失败: {type(e).__name__}: {e}"

    @mcp.tool()
    async def manage_topic(
        action: str,
        topic_key: str | None = None,
        name: str | None = None,
        description: str | None = None,
        keywords: list[str] | None = None,
        parent: str | None = None,
    ) -> str:
        """管理主题 - 创建、更新、删除或查询主题.

        Args:
            action: 操作类型 (create | update | delete | list | suggest_merge)
            topic_key: 主题 key（create/update/delete 时需要）
            name: 主题显示名称（create/update 时使用）
            description: 主题描述（create/update 时使用）
            keywords: 关键词列表（create/update 时使用）
            parent: 父主题 key（create 时使用，用于层级关系）

        Returns:
            操作结果

        Examples:
            # 创建新主题
            manage_topic(action="create", topic_key="agent-design", name="Agent 设计")

            # 列出所有主题
            manage_topic(action="list")

            # 建议合并的相似主题
            manage_topic(action="suggest_merge")
        """
        try:
            topic_manager = AppState.topic_manager()

            if action == "list":
                return _handle_list(topic_manager)
            elif action == "create":
                return _handle_create(topic_manager, topic_key, name, description, keywords, parent)
            elif action == "update":
                return _handle_update(topic_manager, topic_key, name, description, keywords, parent)
            elif action == "delete":
                return _handle_delete(topic_manager, topic_key)
            elif action == "suggest_merge":
                return _handle_suggest_merge(topic_manager)
            else:
                return f"❌ 未知操作: {action}。支持的操作: create, update, delete, list, suggest_merge"

        except Exception as e:
            return f"操作失败: {type(e).__name__}: {e}"


# ── 操作处理函数 ──


def _handle_list(topic_manager: object) -> str:
    """处理 list 操作."""
    from mind.topic.manager import TopicManager

    assert isinstance(topic_manager, TopicManager)
    topics = topic_manager.get_all_topics()
    config = AppState.config()

    lines = [f"## 主题列表 ({len(topics)} 个)", ""]
    lines.append("| Key | 名称 | 关键词数量 | 类型 |")
    lines.append("|-----|------|-----------|------|")

    for key, topic in topics.items():
        topic_type = "核心" if key in config.context.core_topics else "动态"
        lines.append(f"| {key} | {topic.name} | {len(topic.keywords)} | {topic_type} |")

    return "\n".join(lines)


def _handle_create(
    topic_manager: object,
    topic_key: str | None,
    name: str | None,
    description: str | None,
    keywords: list[str] | None,
    parent: str | None,
) -> str:
    """处理 create 操作."""
    from mind.topic.manager import TopicManager

    assert isinstance(topic_manager, TopicManager)

    if not topic_key or not name:
        return "❌ 创建主题需要提供 topic_key 和 name"

    if topic_manager.topic_exists(topic_key):
        return f"❌ 主题 '{topic_key}' 已存在"

    topic = topic_manager.create_topic(
        key=topic_key,
        name=name,
        description=description or f"{name}相关的内容",
        keywords=keywords or [name],
        parent=parent,
        auto_created=False,
    )

    return f"""✅ 主题已创建

Key: {topic_key}
名称: {name}
描述: {topic.description}
关键词: {', '.join(topic.keywords[:5])}
父主题: {parent or '无'}
"""


def _handle_update(
    topic_manager: object,
    topic_key: str | None,
    name: str | None,
    description: str | None,
    keywords: list[str] | None,
    parent: str | None,
) -> str:
    """处理 update 操作."""
    from mind.topic.manager import TopicManager

    assert isinstance(topic_manager, TopicManager)

    if not topic_key:
        return "❌ 更新主题需要提供 topic_key"

    if topic_key not in topic_manager.dynamic_topics:
        return f"❌ 只能更新动态创建的主题（{topic_key} 是核心主题）"

    kwargs: dict[str, object] = {}
    if name is not None:
        kwargs["name"] = name
    if description is not None:
        kwargs["description"] = description
    if keywords is not None:
        kwargs["keywords"] = keywords
    if parent is not None:
        kwargs["parent"] = parent

    topic_manager.update_topic(topic_key, **kwargs)
    return f"✅ 主题 '{topic_key}' 已更新"


def _handle_delete(topic_manager: object, topic_key: str | None) -> str:
    """处理 delete 操作."""
    from mind.topic.manager import TopicManager

    assert isinstance(topic_manager, TopicManager)

    if not topic_key:
        return "❌ 删除主题需要提供 topic_key"

    if topic_key not in topic_manager.dynamic_topics:
        return "❌ 只能删除动态创建的主题"

    topic_manager.delete_topic(topic_key)
    return f"✅ 主题 '{topic_key}' 已删除"


def _handle_suggest_merge(topic_manager: object) -> str:
    """处理 suggest_merge 操作."""
    from mind.topic.manager import TopicManager

    assert isinstance(topic_manager, TopicManager)

    suggestions = topic_manager.suggest_merge_topics()

    if not suggestions:
        return "未找到相似度高的主题对，无需合并。"

    lines = ["## 建议合并的主题对", ""]
    lines.append("| 主题1 | 主题2 | 相似度 |")
    lines.append("|-------|-------|--------|")

    for t1, t2, sim in suggestions[:10]:
        lines.append(f"| {t1} | {t2} | {sim:.2%} |")

    lines.append("")
    lines.append("💡 提示: 使用 `manage_topic(action='delete')` 删除重复主题")

    return "\n".join(lines)
