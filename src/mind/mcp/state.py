"""MCP 全局状态管理."""

from __future__ import annotations

from mind.config.setting import Config, load_config


class AppState:
    """应用状态单例 — 惰性加载配置."""

    _config: Config | None = None

    @classmethod
    def config(cls) -> Config:
        """获取配置（惰性加载）."""
        if cls._config is None:
            cls._config = load_config()
        return cls._config

    @classmethod
    def reset(cls) -> None:
        """重置状态（测试用）."""
        cls._config = None
