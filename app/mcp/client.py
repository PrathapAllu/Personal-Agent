"""MCP client wrapper for sales tools.

Connects to the local FastMCP server (app.mcp.mcp_server) over stdio and
exposes synchronous functions that the LangGraph agent can call as tools.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from fastmcp import Client
from fastmcp.client.transports.stdio import PythonStdioTransport

BASE_DIR = Path(__file__).resolve().parent.parent
_SERVER_SCRIPT = BASE_DIR / "mcp" / "mcp_server.py"


def _run_async(coro):
    """Run an async coroutine from a synchronous context."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is not None and loop.is_running():
        import concurrent.futures

        def _runner():
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)
            try:
                return new_loop.run_until_complete(coro)
            finally:
                new_loop.close()

        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(_runner).result()
    else:
        return asyncio.run(coro)


async def _call_tool(name: str, arguments: dict):
    transport = PythonStdioTransport(
        script_path=_SERVER_SCRIPT,
        args=[],
        cwd=str(BASE_DIR),
    )
    async with Client(transport) as client:
        result = await client.call_tool(name, arguments)
        return result


def _extract_text(result) -> str:
    """Pull the text payload out of a CallToolResult."""
    if getattr(result, "is_error", False):
        raise RuntimeError(f"MCP tool error: {result}")
    content = result.content
    if not content:
        raise RuntimeError("MCP tool returned empty content")
    first = content[0]
    return getattr(first, "text", str(first))


def get_sales_total_mcp(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Get total sales via MCP server. Read-only."""
    args: dict = {}
    if start_date is not None:
        args["start_date"] = start_date
    if end_date is not None:
        args["end_date"] = end_date
    result = _run_async(_call_tool("get_sales_total", args))
    return float(_extract_text(result))


def get_order_count_mcp(
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> int:
    """Get order count via MCP server. Read-only."""
    args: dict = {}
    if status is not None:
        args["status"] = status
    if start_date is not None:
        args["start_date"] = start_date
    if end_date is not None:
        args["end_date"] = end_date
    result = _run_async(_call_tool("get_order_count", args))
    return int(_extract_text(result))