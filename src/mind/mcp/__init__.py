"""MCP 工具注册模块."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from mind.mcp.tools_content import register as register_content


def register_all_tools(mcp: FastMCP) -> None:
    """注册所有 MCP 工具."""
    register_content(mcp)
