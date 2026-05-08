"""MCP Server — LLM Wiki 收集器.

只负责从网页提取内容存入 raw/ 目录。
Ingest 到 wiki/ 由 LLM + AGENT-workflows 驱动。

提供工具:
- collect_content: 收集网页内容到 raw/<domain>/articles/
- list_domains: 列出已配置的知识域
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from mind.mcp import register_all_tools

# 创建 MCP Server
mcp = FastMCP("llm-wiki-collector")

# 注册所有工具
register_all_tools(mcp)


def main() -> None:
    """启动 MCP Server."""
    mcp.run()


if __name__ == "__main__":
    main()
