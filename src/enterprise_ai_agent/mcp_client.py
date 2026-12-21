"""One local MCP session per validated tool request."""

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from .rag import SearchResult

TIMEOUT_SECONDS = 210
SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-X", "utf8", "-m", "enterprise_ai_agent.mcp_server"],
)


class MCPFailure(Exception):
    """The MCP server failed to return a usable result."""


class MCPTimeout(MCPFailure):
    """The session exceeded the request deadline."""


async def _search(query: str) -> SearchResult:
    # The SDK only inherits a restricted subset of the parent's environment.
    env = {key: os.environ[key] for key in ("OLLAMA_URL", "OLLAMA_EMBED_MODEL", "CHROMA_PATH")
           if key in os.environ}
    server = SERVER.model_copy(update={"env": env})
    deadline = asyncio.timeout(TIMEOUT_SECONDS)
    try:
        async with deadline, stdio_client(server) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                result = await session.call_tool("search_knowledge", {"query": query})
    except Exception as exc:
        # AnyIO task groups may wrap a transport error in an ExceptionGroup.
        if deadline.expired():
            raise MCPTimeout("MCP 查詢逾時，已停止。") from exc
        raise MCPFailure("MCP 連線或通訊失敗，請檢查伺服器。") from exc

    if result.isError:
        reason = next((p.text for p in result.content if isinstance(p, TextContent)), "")
        raise MCPFailure(f"MCP 工具執行失敗。{reason[:350]}")
    try:
        return SearchResult.model_validate(result.structuredContent)
    except ValueError as exc:
        raise MCPFailure("MCP 未回傳有效的 RAG 檢索結果。") from exc


def search_knowledge(query: str) -> SearchResult:
    # FastAPI runs the synchronous Agent in a worker thread.
    return asyncio.run(_search(query))
