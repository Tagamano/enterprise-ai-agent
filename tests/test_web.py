import asyncio
from unittest.mock import Mock

import httpx
import pytest

from enterprise_ai_agent.web import app


def request(method: str, path: str, **kwargs: object) -> httpx.Response:
    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(run())


@pytest.fixture
def post(monkeypatch: pytest.MonkeyPatch) -> Mock:
    monkeypatch.setenv("OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test")
    mock = Mock()
    monkeypatch.setattr(httpx, "post", mock)
    return mock


def test_home() -> None:
    response = request("GET", "/")
    assert response.status_code == 200
    assert "IT 維運助理" in response.text
    for path in ("/static/chat.js", "/static/style.css"):
        assert path in response.text
        assert request("GET", path).status_code == 200


def test_chat(post: Mock) -> None:
    answer = "<b>測試</b>\n第二行"
    post.return_value = httpx.Response(
        200, json={"response": answer}, request=httpx.Request("POST", "http://ollama.test")
    )
    response = request("POST", "/api/chat", json={"question": " 磁碟滿了 "})
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == answer
    assert data["status"] == "success"
    assert data["elapsed_ms"] >= 0
    assert data["model"] == "test-model"
    assert post.call_args.args == ("http://ollama.test/api/generate",)
    assert post.call_args.kwargs["json"] == {
        "model": data["model"], "prompt": "磁碟滿了", "stream": False
    }


@pytest.mark.parametrize("body", [
    {}, {"question": "  "}, {"question": None}, {"question": 7},
    {"question": "字" * 4001}, {"question": "test", "model": "other"},
])
def test_validation(post: Mock, body: dict) -> None:
    assert request("POST", "/api/chat", json=body).status_code == 422
    post.assert_not_called()


@pytest.mark.parametrize("failure, code, message", [
    (httpx.ConnectError("offline"), 503, "無法連線"),
    (httpx.ReadTimeout("timeout"), 504, "逾時"),
    (httpx.Response(200, json={}, request=httpx.Request("POST", "http://test")), 502, "有效"),
])
def test_failure(post: Mock, failure: Exception | httpx.Response, code: int, message: str) -> None:
    post.side_effect = [failure]
    response = request("POST", "/api/chat", json={"question": "test"})
    assert response.status_code == code
    data = response.json()
    assert message in data["error"]
    assert data["status"] == "error"
    assert data["model"] == "test-model"
    assert data["elapsed_ms"] >= 0
