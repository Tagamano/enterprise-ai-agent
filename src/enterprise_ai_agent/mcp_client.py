"""One local MCP session per validated tool request."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

TIMEOUT_SECONDS = 20
SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-X", "utf8", "-m", "enterprise_ai_agent.mcp_server"],
)


class MCPFailure(Exception):
    """The MCP server failed to return a usable result."""


class MCPTimeout(MCPFailure):
    """The session exceeded the request deadline."""


async def _search(query: str) -> str:
    deadline = asyncio.timeout(TIMEOUT_SECONDS)
    try:
        async with deadline, stdio_client(SERVER) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                result = await session.call_tool("search_knowledge", {"query": query})
    except Exception as exc:
        # AnyIO task groups may wrap a transport error in an ExceptionGroup.
        if deadline.expired():
            raise MCPTimeout("MCP 查詢逾時，已停止。") from exc
        raise MCPFailure("MCP 連線或通訊失敗，請檢查伺服器。") from exc

    if result.isError:
        raise MCPFailure("MCP 伺服器回報工具執行失敗。")
    text = "\n".join(part.text for part in result.content if isinstance(part, TextContent))
    if not text.strip():
        raise MCPFailure("MCP 工具未回傳有效的文字內容。")
    return text


def search_knowledge(query: str) -> str:
    # FastAPI runs the synchronous Agent in a worker thread.
    return asyncio.run(_search(query))
