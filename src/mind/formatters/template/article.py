from datetime import datetime
from mind.formatters.template.base import BaseTemplate
from typing import Any, TYPE_CHECKING
if(TYPE_CHECKING):
    from mind.extractors.models import ExtractedContent

class ArticleTemplate(BaseTemplate):
    """通用文章模板."""
    
    name = "articles"
    
    def render(self, content: "ExtractedContent", **kwargs: Any) -> str:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        frontmatter = self._format_frontmatter({
            "created": now,
            "modified": now,
            "tags": self._build_tags(content),
            "source-type": "collected",
            "source": content.site_type or "web",
            "url": content.url,
            "author": content.author,
            "site": content.site_name,
            "publish_date": content.publish_date,
            "status": "collected",
        })
        
        lines = [
            frontmatter,
            "",
            f"# {content.title}",
            "",
        ]
        
        # 元信息
        meta_lines = []
        if content.author:
            meta_lines.append(f"**作者**: {content.author}")
        if content.site_name:
            meta_lines.append(f"**来源**: {content.site_name}")
        if content.publish_date:
            meta_lines.append(f"**发布时间**: {content.publish_date}")
        if content.word_count:
            meta_lines.append(f"**字数**: {content.word_count}")
        
        if meta_lines:
            lines.append("> " + " | ".join(meta_lines))
            lines.append("")
        
        if content.summary:
            lines.extend(["## 摘要", "", content.summary, ""])
        
        lines.extend(["## 正文", "", content.content, ""])
        
        lines.extend([
            "## 来源",
            "",
            f"- **原文**: [{content.title}]({content.url})",
        ])
        if content.author:
            lines.append(f"- **作者**: {content.author}")
        
        lines.extend(["", "---", ""])
        
        return "\n".join(lines)
    
    def _build_tags(self, content: "ExtractedContent") -> list[str]:
        tags = ["collected"]
        if content.site_type:
            tags.append(content.site_type)
        if content.topic:
            tags.append(content.topic)
        tags.extend(content.tags)
        return list(set(tags))

