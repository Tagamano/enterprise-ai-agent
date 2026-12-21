import os

import httpx


class OllamaError(Exception):
    """Ollama request or response failure."""


def generate(prompt: str) -> str:
    url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    try:
        response = httpx.post(
            f"{url}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=httpx.Timeout(120, connect=5),
        )
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise OllamaError("Ollama 請求逾時，請稍後再試。") from exc
    except httpx.HTTPStatusError as exc:
        raise OllamaError(
            f"Ollama 回傳 HTTP {exc.response.status_code}，請檢查服務與模型 {model}。"
        ) from exc
    except (httpx.RequestError, httpx.InvalidURL) as exc:
        raise OllamaError("無法連線至 Ollama，請檢查服務與 OLLAMA_URL。") from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise OllamaError("Ollama 回應不是有效的 JSON。") from exc

    answer = data.get("response") if isinstance(data, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise OllamaError("Ollama 未回傳有效的回答。")
    return answer.strip()
