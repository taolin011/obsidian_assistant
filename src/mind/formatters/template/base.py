from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mind.extractors.models import ExtractedContent, Any

class BaseTemplate(ABC):
    """模板基类."""
    
    name: str = "base"
    
    @abstractmethod
    def render(self, content: "ExtractedContent", **kwargs: Any) -> str:
        """渲染内容为 Markdown 格式."""
        pass
    
    def _format_frontmatter(self, data: dict[str, Any]) -> str:
        """生成 YAML Frontmatter."""
        lines = ["---"]
        for key, value in data.items():
            if value:
                if isinstance(value, list):
                    value_str = ", ".join([f'"{v}"' for v in value])
                    lines.append(f"{key}: [{value_str}]")
                elif isinstance(value, str) and (" " in value or ":" in value):
                    lines.append(f'{key}: "{value}"')
                else:
                    lines.append(f"{key}: {value}")
        lines.append("---")
        return "\n".join(lines)

