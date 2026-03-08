"""配置管理模块."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class FeishuConfig:
    """飞书配置."""

    app_id: str = ""
    app_secret: str = ""
    bases: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class TopicConfig:
    """主题配置."""

    name: str = ""
    description: str = ""
    keywords: list[str] = field(default_factory=list)


@dataclass
class ContextConfig:
    """Context 配置."""

    core_topics: dict[str, TopicConfig] = field(default_factory=dict)
    custom_topics: dict[str, TopicConfig] = field(default_factory=dict)

    def get_all_topics(self) -> dict[str, TopicConfig]:
        """获取所有主题（核心+自定义）."""
        return {**self.core_topics, **self.custom_topics}


@dataclass
class RoutingConfig:
    """路由配置."""

    strategy: str = "keyword_match"  # keyword_match | ai_analysis
    threshold: float = 0.3
    allow_multi_topic: bool = True


@dataclass
class SyncConfig:
    """同步配置."""

    raw_dir: str = "data/raw"
    context_dir: str = "data/context"
    keep_history: bool = False


@dataclass
class Config:
    """主配置类."""

    context: ContextConfig = field(default_factory=ContextConfig)
    routing: RoutingConfig = field(default_factory=RoutingConfig)
    sync: SyncConfig = field(default_factory=SyncConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        """从字典创建配置."""

        # 解析 Context 配置
        context_data = data.get("context", {})
        core_topics = {
            k: TopicConfig(
                name=v.get("name", ""),
                description=v.get("description", ""),
                keywords=v.get("keywords", []),
            )
            for k, v in context_data.get("core_topics", {}).items()
        }
        custom_topics = {
            k: TopicConfig(
                name=v.get("name", ""),
                description=v.get("description", ""),
                keywords=v.get("keywords", []),
            )
            for k, v in context_data.get("custom_topics", {}).items()
        }
        context = ContextConfig(core_topics=core_topics, custom_topics=custom_topics)

        # 解析路由配置
        routing_data = data.get("routing", {})
        routing = RoutingConfig(
            strategy=routing_data.get("strategy", "keyword_match"),
            threshold=routing_data.get("threshold", 0.3),
            allow_multi_topic=routing_data.get("allow_multi_topic", True),
        )

        # 解析同步配置
        sync_data = data.get("sync", {})
        sync = SyncConfig(
            raw_dir=sync_data.get("raw_dir", "data/raw"),
            context_dir=sync_data.get("context_dir", "data/context"),
            keep_history=sync_data.get("keep_history", False),
        )

        return cls(context=context, routing=routing, sync=sync)

def find_config_file() -> Path | None:
    """查找配置文件."""
    # 按优先级查找
    candidates = [
        Path("config.yaml"),
    ]

    for candidate in candidates:
        if candidate and candidate.exists():
            return candidate

    return None


def load_config(config_path: Path | str | None = None) -> Config:
    """加载配置."""
    if config_path:
        config_file = Path(config_path)
    else:
        config_file = find_config_file()

    if not config_file or not config_file.exists():
        raise FileNotFoundError(
            "未找到配置文件。请复制 config.example.yaml 为 config.yaml 并填入配置。"
        )

    with open(config_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    return Config.from_dict(data)
