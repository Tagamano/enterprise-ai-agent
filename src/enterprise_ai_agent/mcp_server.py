"""Read-only SOP server. Standard output is reserved for MCP."""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import tools

server = FastMCP("enterprise-it-sop")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True), structured_output=False)
def search_knowledge(query: str) -> str:
    """查詢模擬企業內部 VPN、印表機及密碼重設 SOP。"""
    params = tools.SearchArgs(query=query)
    return tools.search_knowledge(params.query)


if __name__ == "__main__":
    server.run(transport="stdio")
