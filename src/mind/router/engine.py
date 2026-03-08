"""Context 路由引擎 - 负责将内容路由到对应主题."""

from __future__ import annotations

import re
from typing import Any

from mind.config.setting import Config, TopicConfig
from mind.topic.manager import TopicManager



class RouterEngine:
    """Context 路由引擎 - 将原始数据路由到对应主题.

    职责单一：只负责"这条数据该归到哪个主题"，不涉及格式化和文件写入。
    """

    def __init__(self, config: Config) -> None:
        self.config = config
        self.topic_manager = TopicManager(config, config.sync.raw_dir)
        self.topics = self.topic_manager.get_all_topics()
        self.routing_config = config.routing

    def _calculate_match_score(self, record: dict[str, Any], topic: TopicConfig) -> float:
        """计算记录与主题的匹配分数."""
        if not topic.keywords:
            return 0.0

        # 构建待匹配的文本
        texts_to_match = []

        # 标题权重最高
        if title := record.get("title"):
            texts_to_match.append(str(title))
            texts_to_match.append(str(title))  # 标题算两次，增加权重

        # 内容
        if content := record.get("content"):
            texts_to_match.append(str(content))

        # 标签
        if tags := record.get("tags"):
            if isinstance(tags, list):
                texts_to_match.extend(str(t) for t in tags)
            else:
                texts_to_match.append(str(tags))

        full_text = " ".join(texts_to_match).lower()

        # 计算匹配的关键词数量
        matched_keywords = 0
        for keyword in topic.keywords:
            keyword_lower = keyword.lower()
            # 支持简单正则
            if keyword_lower.startswith("regex:"):
                pattern = keyword_lower[6:]
                if re.search(pattern, full_text):
                    matched_keywords += 1
            else:
                if keyword_lower in full_text:
                    matched_keywords += 1

        # 返回匹配比例
        return matched_keywords / len(topic.keywords)

    def route(self, record: dict[str, Any]) -> list[str]:
        """将单条记录路由到对应主题，返回主题 key 列表."""
        matches: list[tuple[str, float]] = []

        for topic_key, topic in self.topics.items():
            score = self._calculate_match_score(record, topic)
            if score >= self.routing_config.threshold:
                matches.append((topic_key, score))

        if not matches:
            # 检查记录是否有默认主题配置
            default_topic = record.get("default_topic")
            if default_topic and self.topic_manager.topic_exists(default_topic):
                return [default_topic]

            # 尝试自动创建主题
            if title := record.get("title"):
                content = record.get("content", "")
                topic_key, _ = self.topic_manager.auto_create_topic_from_content(
                    content=content,
                    title=title,
                    suggested_key=record.get("suggested_topic"),
                )
                return [topic_key]

            return []

        # 按匹配分数排序
        matches.sort(key=lambda x: x[1], reverse=True)

        if self.routing_config.allow_multi_topic:
            # 允许多主题：返回所有超过阈值的
            return [key for key, _ in matches]
        else:
            # 只返回最匹配的一个
            return [matches[0][0]]

    def route_batch(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        """批量路由记录，按主题分组."""
        all_topic_keys = set(self.topics.keys())
        result: dict[str, list[dict[str, Any]]] = {key: [] for key in all_topic_keys}

        for record in records:
            topics = self.route(record)
            for topic_key in topics:
                if topic_key not in result:
                    result[topic_key] = []
                result[topic_key].append(record)

        return result
