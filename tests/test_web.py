import asyncio
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from enterprise_ai_agent.web import app
from enterprise_ai_agent import agent, mcp_client, rag


def request(method: str, path: str, **kwargs: object) -> httpx.Response:
    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(run())


@pytest.fixture
def post(monkeypatch: pytest.MonkeyPatch) -> Mock:
    monkeypatch.setenv("OLLAMA_MODEL", "test-model")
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


def test_chat(post: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test")
    answer = "<b>測試</b>\n第二行"
    post.return_value = httpx.Response(
        200, json={"message": {"role": "assistant", "content": answer}},
        request=httpx.Request("POST", "http://ollama.test")
    )
    response = request("POST", "/api/chat", json={"question": " 你好 "})
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == answer
    assert data["status"] == "success"
    assert data["elapsed_ms"] >= 0
    assert data["model"] == "test-model"
    assert post.call_args.args == ("http://ollama.test/api/chat",)
    payload = post.call_args.kwargs["json"]
    assert payload["model"] == data["model"]
    assert payload["stream"] is False
    assert payload["messages"][-1] == {"role": "user", "content": "你好"}
    assert payload["tools"][0]["function"]["name"] == "search_knowledge"
    assert [step["type"] for step in data["steps"]] == ["model"]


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
    assert data["steps"][-1]["status"] == "error"
    assert data["status"] == "error"
    assert data["model"] == "test-model"
    assert data["elapsed_ms"] >= 0


def model_reply(*calls: dict, content: str = "") -> httpx.Response:
    message = {"role": "assistant", "content": content, "tool_calls": list(calls)}
    return httpx.Response(
        200, json={"message": message}, request=httpx.Request("POST", "http://ollama.test")
    )


def search(query: str) -> dict:
    return {"function": {"name": "search_knowledge", "arguments": {"query": query}}}


def test_agent_round_trip(index: Path, post: Mock) -> None:
    first = model_reply(search("VPN"), search("印表機"))
    post.side_effect = [first, model_reply(search("密碼")), model_reply(content="選總部設定檔 [IT-001:1]")]
    response = request("POST", "/api/chat", json={"question": "查詢 SOP"})
    assert response.status_code == 200
    assert response.json()["answer"] == "選總部設定檔 [IT-001:1]"
    steps = response.json()["steps"]
    sources = response.json()["sources"]
    assert {s["file"] for s in sources} == {"vpn.md", "printer.md", "password.md"}
    assert sum(s.get("result_count", 0) for s in steps) == len(sources)
    assert [s["type"] for s in steps] == ["model", "tool", "tool", "model", "tool", "model"]
    assert all(s["status"] == "success" and s["elapsed_ms"] >= 0 for s in steps)
    for step in (steps[1], steps[2], steps[4]):
        assert step["protocol"] == "MCP"
        assert step["transport"] == "stdio"
        assert step["name"] == "search_knowledge"
    messages = post.call_args.kwargs["json"]["messages"]
    assert messages[2] == first.json()["message"]
    for index, keyword in [(3, "總部設定檔"), (4, "測試頁"), (6, "身分驗證")]:
        assert messages[index]["role"] == "tool"
        assert messages[index]["tool_name"] == "search_knowledge"
        assert "模擬企業內部資料" in messages[index]["content"]
        assert keyword in messages[index]["content"]


def test_policy_without_retrieval(index: Path, post: Mock) -> None:
    post.return_value = model_reply(content="每月補助五千元")
    data = request("POST", "/api/chat", json={"question": "公司交通補助規定？"}).json()
    assert data["sources"] == []
    assert "沒有足夠" in data["answer"]
    assert [step["type"] for step in data["steps"]] == ["model", "tool", "model"]
    assert data["steps"][1]["protocol"] == "MCP"


def test_no_sources_overrides_unsupported_claim(post: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    async def empty(query: str) -> rag.SearchResult:
        return rag.SearchResult(sources=[], elapsed_ms=3)

    monkeypatch.setattr(mcp_client, "_search", empty)
    post.side_effect = [model_reply(search("補助")), model_reply(content="每月補助五千元")]
    data = request("POST", "/api/chat", json={"question": "補助"}).json()
    assert data["sources"] == []
    assert data["steps"][1]["result_count"] == 0
    assert "沒有足夠" in data["answer"]
    assert "五千" not in data["answer"]


@pytest.mark.parametrize("name, args", [
    ("os.system", {"query": "VPN"}),
    ([], {}),
    ("search_knowledge", {}),
    ("search_knowledge", {"query": "  "}),
    ("search_knowledge", {"query": 123}),
    ("search_knowledge", {"query": "x" * 201}),
    ("search_knowledge", {"query": "VPN", "command": "anything"}),
    ("search_knowledge", "VPN"),
])
def test_agent_rejection(post: Mock, name: object, args: object) -> None:
    post.return_value = model_reply({"function": {"name": name, "arguments": args}})
    response = request("POST", "/api/chat", json={"question": "test"})
    assert response.status_code == 502
    assert response.json()["steps"][-1]["status"] == "rejected"
    assert "protocol" not in response.json()["steps"][-1]
    post.assert_called_once()


@pytest.mark.parametrize("fallback", [True, False])
def test_mcp_unavailable(post: Mock, monkeypatch: pytest.MonkeyPatch, fallback: bool) -> None:
    monkeypatch.setattr(mcp_client.SERVER, "args", ["-c", "raise SystemExit(1)"])
    post.return_value = model_reply(content="資料不足") if fallback else model_reply(search("VPN"))
    response = request("POST", "/api/chat", json={"question": "VPN"})
    assert response.status_code == 502
    assert "MCP" in response.json()["error"]
    step = response.json()["steps"][-1]
    assert step["protocol"] == "MCP"
    assert step["status"] == "error"
    post.assert_called_once()


@pytest.fixture
def stub_session(monkeypatch: pytest.MonkeyPatch) -> None:
    async def reply(query: str) -> rag.SearchResult:
        return rag.SearchResult(sources=rag.read_chunks(Path("knowledge"))[:1], elapsed_ms=1)

    monkeypatch.setattr(mcp_client, "_search", reply)


def test_model_limit(post: Mock, stub_session: None) -> None:
    post.return_value = model_reply(search("VPN"))
    response = request("POST", "/api/chat", json={"question": "test"})
    assert response.status_code == 502
    assert "模型呼叫上限" in response.json()["error"]
    assert post.call_count == 5
    assert sum(s["type"] == "tool" for s in response.json()["steps"]) == 4


def test_tool_limit(post: Mock, stub_session: None) -> None:
    post.return_value = model_reply(*[search("VPN")] * 6)
    response = request("POST", "/api/chat", json={"question": "test"})
    assert response.status_code == 502
    assert "工具執行上限" in response.json()["error"]
    assert sum(s["type"] == "tool" for s in response.json()["steps"]) == 5
    post.assert_called_once()


def test_final_answer_at_limit(post: Mock, stub_session: None) -> None:
    post.side_effect = [
        model_reply(search("VPN"), search("印表機")),
        *[model_reply(search("密碼")) for _ in range(3)],
        model_reply(content="提出申請 [IT-005:1]"),
    ]
    response = request("POST", "/api/chat", json={"question": "test"})
    assert response.status_code == 200
    assert len(response.json()["steps"]) == 10


@pytest.mark.parametrize("first", [
    model_reply(content="資料不足"),
    model_reply(content="   "),
    model_reply(content='雜訊 {"name":"create_ticket","arguments":{}}'),
    model_reply({"function": {"name": "create_ticket", "arguments": {}}}),
])
def test_missing_search_recovery(first: httpx.Response, post: Mock, stub_session: None) -> None:
    post.side_effect = [first, model_reply(content="[IT-005:1]")]
    question = "內部系統的角色要向誰申請？"
    data = request("POST", "/api/chat", json={"question": question}).json()
    assert data["status"] == "success"
    assert [step["name"] for step in data["steps"]] == [
        "test-model", "search_knowledge", "test-model"
    ]
    assert data["sources"][0]["text"] in data["answer"]
    assert "[IT-005:1]" in data["answer"]
    payload = post.call_args.kwargs["json"]
    assert payload["messages"][2]["tool_calls"][0]["function"]["arguments"]["query"] == question
    assert [tool["function"]["name"] for tool in payload["tools"]] == ["search_knowledge"]


def test_refusal_without_topic_keyword(post: Mock, stub_session: None) -> None:
    post.side_effect = [model_reply(content="沒有足夠資訊"), model_reply(content="資料不足")]
    data = request("POST", "/api/chat", json={"question": "能核銷嗎？"}).json()
    assert data["steps"][1]["name"] == "search_knowledge"
    assert data["answer"] == agent.UNKNOWN


@pytest.mark.parametrize("question", ["如何建立工單？", "不要報修", "如何排除故障？", "請說明開單流程"])
def test_block_ticket_after_search(question: str, post: Mock, stub_session: None) -> None:
    post.side_effect = [
        model_reply(search("維修")),
        model_reply({"function": {"name": "create_ticket", "arguments": {}}}),
        model_reply(content="資料不足"),
    ]
    data = request("POST", "/api/chat", json={"question": question}).json()
    assert data["status"] == "success"
    assert [s["name"] for s in data["steps"] if s["type"] == "tool"] == ["search_knowledge"]


@pytest.mark.parametrize("bad", ["沒有引用", "請申請 [IT-005:1] [IT-999:1]", "請申請 [IT-005:2]"])
def test_citation_repair(bad: str, post: Mock, stub_session: None) -> None:
    post.side_effect = [
        model_reply(search("權限")), model_reply(content=bad),
        model_reply(content="填寫業務理由 [IT-005:1]"),
    ]
    data = request("POST", "/api/chat", json={"question": "申請權限"}).json()
    assert data["answer"] == "填寫業務理由 [IT-005:1]"
    assert post.call_count == 3


def test_only_selected_passages_are_expanded() -> None:
    sources = {"DOC-1:1": "步驟及警告", "DOC-1:2": "其他段落"}
    assert agent.grounded_answer("[DOC-1:1]", sources) == "模擬企業資料\n步驟及警告 [DOC-1:1]"


def test_empty_smalltalk_retries_without_tools(post: Mock) -> None:
    post.side_effect = [model_reply(content=" "), model_reply(content="你好！")]
    data = request("POST", "/api/chat", json={"question": "嗨"}).json()
    assert data["answer"] == "你好！"
    assert [s["status"] for s in data["steps"]] == ["error", "success"]


@pytest.mark.parametrize("question", ["我要報修嗎？", "請問報修流程", "請勿開單", "建立工單需要什麼？"])
def test_ticket_questions_are_not_requests(question: str) -> None:
    assert not agent.requests_ticket(question)


@pytest.mark.parametrize("question", ["請幫我報修印表機", "系統故障，請開一張工單", "我要開單"])
def test_explicit_request(question: str) -> None:
    assert agent.requests_ticket(question)


@pytest.mark.parametrize("content", [" ", "虛構來源 [IT-999:1]"])
def test_repair_budget(content: str, post: Mock, stub_session: None) -> None:
    post.return_value = model_reply(content=content)
    response = request("POST", "/api/chat", json={"question": "內部系統故障"})
    assert response.status_code == 502
    assert post.call_count == 5
    assert len(response.json()["steps"]) == 6
