"""MCP Server 全局状态管理."""

from __future__ import annotations

from mind.config.setting import Config, load_config
from mind.topic.manager import TopicManager



class AppState:
    """MCP Server 全局状态（惰性初始化）."""

    _config: Config | None = None
    _topic_manager: TopicManager | None = None

    @classmethod
    def config(cls) -> Config:
        """获取配置（带缓存）."""
        if cls._config is None:
            cls._config = load_config()
        return cls._config

    @classmethod
    def topic_manager(cls) -> TopicManager:
        """获取主题管理器（带缓存）."""
        if cls._topic_manager is None:
            config = cls.config()
            cls._topic_manager = TopicManager(config, config.sync.raw_dir)
        return cls._topic_manager

    @classmethod
    def reset(cls) -> None:
        """重置缓存（测试用）."""
        cls._config = None
        cls._topic_manager = None
