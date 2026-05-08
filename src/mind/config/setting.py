"""配置管理模块 — LLM Wiki 收集器."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class DomainConfig:
    """域配置."""

    name: str = ""
    description: str = ""


@dataclass
class Config:
    """主配置类."""

    wiki_path: str = ""
    domains: dict[str, DomainConfig] = field(default_factory=dict)

    @property
    def raw_dir(self) -> Path:
        """raw/ 目录路径."""
        return Path(self.wiki_path) / "raw"

    def domain_exists(self, domain: str) -> bool:
        """检查域是否存在."""
        return domain in self.domains

    def get_domain_names(self) -> list[str]:
        """获取所有域 ID."""
        return list(self.domains.keys())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        """从字典创建配置."""
        wiki_path = data.get("wiki_path", "")

        domains_data = data.get("domains", {})
        domains = {
            k: DomainConfig(
                name=v.get("name", ""),
                description=v.get("description", ""),
            )
            for k, v in domains_data.items()
        }

        return cls(wiki_path=wiki_path, domains=domains)


def find_config_file() -> Path | None:
    """查找配置文件."""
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
            "未找到配置文件。请创建 config.yaml 并配置 wiki_path 和 domains。"
        )

    with open(config_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    return Config.from_dict(data)
