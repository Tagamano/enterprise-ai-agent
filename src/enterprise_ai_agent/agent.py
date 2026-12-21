from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter

from . import ollama_client as ollama
from . import tickets, tools

MAX_MODELS = 5
MAX_TOOLS = 5
SYSTEM = (
    "你是 IT 維運助理，請用繁體中文回答。一般問題直接回答。"
    "需要公司內部 SOP 時，使用 search_knowledge 查詢主題關鍵字。"
    "取得結果後依據資料回答，註明是模擬企業內部資料。查無資料請明說。"
    "不要重複相同查詢，不要編造工具結果。"
    "使用者要求開單、建立工單或報修時，直接呼叫 create_ticket 工具，不必先查 SOP。"
    "依問題摘要填 title、description，自行選擇 category，例如印表機卡紙屬於硬體，VPN 屬於網路。"
    "priority 未指定則填中。"
    "你只能提出工單草稿，不能批准、取消或聲稱已建單。"
)


class LimitError(Exception):
    """No budget left to complete the request."""


@contextmanager
def record(steps: list[dict], kind: str, name: str) -> Iterator[None]:
    step: dict = {"type": kind, "name": name, "status": "error"}
    steps.append(step)
    start = perf_counter()
    try:
        yield
        step["status"] = "success"
    except tools.Rejected:
        step["status"] = "rejected"
        raise
    finally:
        if kind == "tool" and step["status"] != "rejected":
            tool = tools.REGISTRY[name]
            step.update(protocol=tool.protocol, transport=tool.transport)
        step["elapsed_ms"] = round((perf_counter() - start) * 1000, 2)


def run(question: str, steps: list[dict], owner: str = "") -> str | dict:
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    definitions = tools.definitions()
    used = 0
    for turn in range(MAX_MODELS):
        with record(steps, "model", ollama.model_name()):
            message = ollama.chat(messages, definitions)
        calls = message.get("tool_calls")
        if not calls:
            return message["content"].strip()
        if turn + 1 == MAX_MODELS:
            break
        messages.append(message)
        for call in calls:
            if used >= MAX_TOOLS:
                raise LimitError("已達 5 次工具執行上限，已停止。")
            function = call.get("function") if isinstance(call, dict) else None
            name = function.get("name") if isinstance(function, dict) else None
            valid = isinstance(name, str) and len(name) <= 100 and name.strip()
            with record(steps, "tool", name if valid else "名稱無效"):
                if not valid:
                    raise tools.Rejected("工具名稱無效。")
                result = tools.execute(name, function.get("arguments"))
                if isinstance(result, tickets.TicketDraft):
                    if not owner:
                        raise tools.ToolError("缺少工單確認工作階段。")
                    preview = tickets.propose(owner, result)
            used += 1
            if isinstance(result, tickets.TicketDraft):
                steps[-1].update(status="pending", request_id=preview["id"])
                return preview
            messages.append({"role": "tool", "tool_name": name, "content": result})
    raise LimitError(f"已達 {MAX_MODELS} 次模型呼叫上限，無法取得最終回答。")
