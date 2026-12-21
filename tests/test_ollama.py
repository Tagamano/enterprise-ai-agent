import sys
from unittest.mock import Mock

import httpx
import pytest

from enterprise_ai_agent.__main__ import main
from enterprise_ai_agent.ollama_client import OllamaError, generate


@pytest.fixture
def post(monkeypatch: pytest.MonkeyPatch) -> Mock:
    monkeypatch.delenv("OLLAMA_URL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    mock = Mock()
    monkeypatch.setattr(httpx, "post", mock)
    return mock


def reply(status: int = 200, body: str = '{"response":" OK "}') -> httpx.Response:
    return httpx.Response(status, text=body, request=httpx.Request("POST", "http://test"))


def test_defaults(post: Mock) -> None:
    post.return_value = reply()
    assert generate("test") == "OK"
    assert post.call_args.args == ("http://localhost:11434/api/generate",)
    assert post.call_args.kwargs["json"] == {
        "model": "qwen2.5:3b", "prompt": "test", "stream": False
    }


def test_environment(post: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OLLAMA_URL", "http://test:1234/")
    monkeypatch.setenv("OLLAMA_MODEL", "custom")
    post.return_value = reply()
    generate("test")
    assert post.call_args.args == ("http://test:1234/api/generate",)
    assert post.call_args.kwargs["json"]["model"] == "custom"


@pytest.mark.parametrize("body", ["bad", "[]", "{}", '{"response":1}', '{"response":" "}'])
def test_invalid_response(post: Mock, body: str) -> None:
    post.return_value = reply(body=body)
    with pytest.raises(OllamaError):
        generate("test")


@pytest.mark.parametrize("error, message", [
    (httpx.ConnectError("offline"), "無法連線"),
    (httpx.ReadTimeout("timeout"), "逾時"),
])
def test_network_failure(post: Mock, error: Exception, message: str) -> None:
    post.side_effect = error
    with pytest.raises(OllamaError, match=message):
        generate("test")


def test_cli(post: Mock, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "argv", ["enterprise-ai-agent"])
    monkeypatch.setattr("builtins.input", lambda _: "test")
    post.return_value = reply()
    assert main() == 0
    assert capsys.readouterr().out == "OK\n"

    monkeypatch.setattr(sys, "argv", ["enterprise-ai-agent", "question"])
    post.return_value = reply(404)
    assert main() == 1
    assert "HTTP 404" in capsys.readouterr().err
