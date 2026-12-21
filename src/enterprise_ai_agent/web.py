from pathlib import Path
from time import perf_counter

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import agent, mcp_client, tools
from . import ollama_client as ollama

app = FastAPI(title="企業 IT 維運助理")
static = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=static), name="static")


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(static / "index.html")


@app.post("/api/chat")
def chat(request: ChatRequest) -> JSONResponse:
    model = ollama.model_name()
    steps = []
    start = perf_counter()
    try:
        answer = agent.run(request.question, steps)
        code = 200
        result = {"status": "success", "answer": answer}
    except (ollama.OllamaError, tools.ToolError, agent.LimitError, mcp_client.MCPFailure) as exc:
        code = 502
        if isinstance(exc, (ollama.OllamaTimeout, mcp_client.MCPTimeout)):
            code = 504
        elif isinstance(exc, ollama.OllamaUnavailable):
            code = 503
        result = {"status": "error", "error": str(exc)}

    return JSONResponse(
        {**result, "model": model, "steps": steps,
         "elapsed_ms": round((perf_counter() - start) * 1000)},
        status_code=code,
    )
