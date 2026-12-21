from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import mcp_client, tickets


class ToolError(Exception):
    """Rejected or failed tool request."""


class Rejected(ToolError):
    """The handler was never invoked."""


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=200, description="SOP 主題或關鍵字")


# 課程示範用的模擬企業內部資料
SOPS = {
    ("vpn", "遠端連線"): "VPN 連線：確認網路正常，開啟公司 VPN，選取總部設定檔，登入並完成多因素驗證。若失敗，記下錯誤碼聯絡 IT。",
    ("印表機", "列印", "打印", "printer"): "印表機：確認電源與公司網路，檢查紙張及卡紙，確認列印佇列未暫停，再列印測試頁。",
    ("密碼", "密碼重設", "密码", "password"): "密碼重設：從公司登入頁選擇「忘記密碼」，完成身分驗證後設定新密碼。若無法驗證，請聯絡服務台。",
}


def search_knowledge(query: str) -> str:
    matches = [
        text for keys, text in SOPS.items()
        if any(key in query.casefold() for key in keys)
    ]
    return "【模擬企業內部資料】\n" + ("\n".join(matches) or "查無符合的 SOP。")


@dataclass(frozen=True)
class Tool:
    description: str
    parameters: type[BaseModel]
    handler: Callable[..., str | tickets.TicketDraft]
    protocol: str
    transport: str


REGISTRY = {
    "search_knowledge": Tool(
        "唯讀查詢模擬企業內部 SOP，支援 VPN、印表機及密碼重設。",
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


def execute(name: str, arguments: object) -> str | tickets.TicketDraft:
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
