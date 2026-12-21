import sqlite3
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from typing import Literal
from time import perf_counter

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import agent, mcp_client, tickets, tools
from . import ollama_client as ollama

app = FastAPI(title="企業 IT 維運助理")
static = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=static), name="static")


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)


def session(request: Request, response: Response) -> str:
    token = request.cookies.get("ticket_session")
    if not token:
        token = token_urlsafe(32)
        response.set_cookie("ticket_session", token, httponly=True, samesite="strict")
    return sha256(token.encode()).hexdigest()


@app.get("/")
def index(request: Request) -> FileResponse:
    response = FileResponse(static / "index.html")
    response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    session(request, response)
    return response


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["confirm", "cancel"]


@app.exception_handler(sqlite3.Error)
async def database_error(request: Request, exc: sqlite3.Error) -> JSONResponse:
    return JSONResponse({"error": "工單資料庫無法使用，請稍後再試。"}, status_code=503)


@app.get("/api/tickets")
def overview(request: Request, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return tickets.overview(session(request, response))


@app.post("/api/tickets/{key}/decision")
def decide(key: str, body: Decision, request: Request, response: Response) -> dict:
    result = tickets.decide(session(request, response), key, body.action)
    if result["state"] == "missing":
        response.status_code = 404
        result["error"] = "找不到此請求。"
    elif result.get("conflict"):
        response.status_code = 409
        result["error"] = "請求已過期。" if result["state"] == "expired" else "此請求已處理。"
    return result


@app.post("/api/chat")
def chat(body: ChatRequest, request: Request, response: Response) -> dict:
    owner = session(request, response)
    model = ollama.model_name()
    steps = []
    start = perf_counter()
    try:
        answer = agent.run(body.question, steps, owner)
        code = 200
        if isinstance(answer, dict):
            result = {"status": "pending", "pending": answer,
                      "answer": "已提出本機模擬工單，請核對預覽後確認或取消。"}
        else:
            result = {"status": "success", "answer": answer}
    except (sqlite3.Error, OSError):
        code = 503
        result = {"status": "error", "error": "無法儲存工單草稿。"}
    except (ollama.OllamaError, tools.ToolError, agent.LimitError, mcp_client.MCPFailure) as exc:
        code = 502
        if isinstance(exc, (ollama.OllamaTimeout, mcp_client.MCPTimeout)):
            code = 504
        elif isinstance(exc, ollama.OllamaUnavailable):
            code = 503
        result = {"status": "error", "error": str(exc)}

    response.status_code = code
    sources = {c.id: c for step in steps for c in step.pop("sources", [])}
    return {**result, "model": model, "steps": steps, "sources": list(sources.values()),
            "elapsed_ms": round((perf_counter() - start) * 1000)}
