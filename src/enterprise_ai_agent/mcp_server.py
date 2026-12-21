"""Read-only SOP server. Standard output is reserved for MCP."""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import rag, tools

server = FastMCP("enterprise-it-sop")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def search_knowledge(query: str) -> rag.SearchResult:
    """透過向量檢索查詢課程用模擬企業 IT 文件。"""
    params = tools.SearchArgs(query=query)
    return rag.search(params.query)


if __name__ == "__main__":
    # Load native libraries before the Windows stdio reader blocks on stdin.
    import chromadb  # noqa: F401

    server.run(transport="stdio")
