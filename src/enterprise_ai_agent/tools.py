from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import mcp_client, rag, tickets


class ToolError(Exception):
    """Rejected or failed tool request."""


class Rejected(ToolError):
    """The handler was never invoked."""


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=200, description="SOP 主題或關鍵字")


@dataclass(frozen=True)
class Tool:
    description: str
    parameters: type[BaseModel]
    handler: Callable[..., rag.SearchResult | tickets.TicketDraft]
    protocol: str
    transport: str


REGISTRY = {
    "search_knowledge": Tool(
        "語意檢索模擬企業內部文件，包含 VPN、印表機、密碼政策、網路及系統權限申請。請提供完整問題。",
        SearchArgs,
        mcp_client.search_knowledge,
        "MCP",
        "stdio",
    ),
    "create_ticket": Tool(
        "使用者要求報修或開工單時提出草稿，須由本人在網頁確認。使用繁體中文填寫。",
        tickets.TicketDraft,
        tickets.create_ticket,
        "local",
        "SQLite",
    ),
}


def definitions() -> list[dict]:
    return [
        {"type": "function", "function": {
            "name": name,
            "description": tool.description,
            "parameters": tool.parameters.model_json_schema(),
        }}
        for name, tool in REGISTRY.items()
    ]


def execute(name: str, arguments: object) -> rag.SearchResult | tickets.TicketDraft:
    tool = REGISTRY.get(name)
    if tool is None:
        raise Rejected("拒絕未註冊的工具。")
    try:
        params = tool.parameters.model_validate(arguments)
    except ValidationError as exc:
        raise Rejected("拒絕無效的工具參數。") from exc
    try:
        return tool.handler(**params.model_dump())
    except mcp_client.MCPFailure:
        raise
    except Exception as exc:
        raise ToolError("工具執行失敗。") from exc
