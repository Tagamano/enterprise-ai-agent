import os

import httpx


class OllamaError(Exception):
    """Ollama request or response failure."""


class EmptyReply(OllamaError):
    """The assistant returned neither text nor tool calls."""


class OllamaTimeout(OllamaError):
    """The model did not respond in time."""


class OllamaUnavailable(OllamaError):
    """The model service could not be reached."""


def model_name() -> str:
    return os.getenv("OLLAMA_MODEL", "qwen2.5:3b")


def _post(endpoint: str, **payload: object) -> dict:
    url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = model_name()
    try:
        response = httpx.post(
            f"{url}/api/{endpoint}",
            json={"model": model, "stream": False, **payload},
            timeout=httpx.Timeout(120, connect=5),
        )
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise OllamaTimeout("Ollama 請求逾時，請稍後再試。") from exc
    except httpx.HTTPStatusError as exc:
        raise OllamaError(
            f"Ollama 回傳 HTTP {exc.response.status_code}，請檢查服務與模型 {model}。"
        ) from exc
    except (httpx.RequestError, httpx.InvalidURL) as exc:
        raise OllamaUnavailable("無法連線至 Ollama，請檢查服務與 OLLAMA_URL。") from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise OllamaError("Ollama 回應不是有效的 JSON。") from exc

    if not isinstance(data, dict) or data.get("error"):
        raise OllamaError("Ollama 未回傳有效的資料。")
    return data


def generate(prompt: str) -> str:
    answer = _post("generate", prompt=prompt).get("response")
    if not isinstance(answer, str) or not answer.strip():
        raise OllamaError("Ollama 未回傳有效的回答。")
    return answer.strip()


def chat(messages: list[dict], tools: list[dict]) -> dict:
    message = _post("chat", messages=messages.copy(), tools=tools).get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise OllamaError("Ollama 未回傳有效的助理訊息。")
    calls = message.get("tool_calls", [])
    content = message.get("content", "")
    if not isinstance(calls, list) or not isinstance(content, str):
        raise OllamaError("Ollama 訊息格式異常。")
    if not calls and not content.strip():
        raise EmptyReply("Ollama 未回傳回答或工具呼叫。")
    return message
