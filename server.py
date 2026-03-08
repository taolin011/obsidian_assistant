"""MCP Server - 为 Claude Code 提供个人助手工具.

支持功能:
- 数据同步 (sync_data)
- 内容收集 (collect_content) - 支持 Obsidian 格式和 __collected 目录
- 笔记添加 (add_note) - 支持 Obsidian 格式和 __created 目录
- 主题管理 (manage_topic) - 动态主题创建和管理
- Ship-Learn-Next 学习计划
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from mind.mcp import register_all_tools

# 创建 MCP Server
mcp = FastMCP("personal-assistant")

# 注册所有工具
register_all_tools(mcp)


def main() -> None:
    """启动 MCP Server."""
    mcp.run()


if __name__ == "__main__":
    main()
