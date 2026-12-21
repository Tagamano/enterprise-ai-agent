from pathlib import Path

import pytest

from enterprise_ai_agent import mcp_client, tools


def test_stdio_search(monkeypatch: pytest.MonkeyPatch) -> None:
    # The parent process must not perform the search itself.
    def forbidden(query: str) -> str:
        pytest.fail("local search bypassed MCP")

    monkeypatch.setattr(tools, "search_knowledge", forbidden)
    result = tools.execute("search_knowledge", {"query": "印表機"})
    assert "模擬企業內部資料" in result
    assert "列印測試頁" in result


def test_server_rejects_blank_query() -> None:
    with pytest.raises(mcp_client.MCPFailure, match="工具執行失敗"):
        mcp_client.search_knowledge("   ")


def test_timeout_closes_stdin(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    marker = tmp_path / "closed"
    script = (
        "import sys, pathlib; sys.stdin.buffer.read(); "
        "pathlib.Path(sys.argv[1]).touch()"
    )
    monkeypatch.setattr(mcp_client.SERVER, "args", ["-c", script, str(marker)])
    monkeypatch.setattr(mcp_client, "TIMEOUT_SECONDS", 1)
    with pytest.raises(mcp_client.MCPTimeout):
        tools.execute("search_knowledge", {"query": "VPN"})
    assert marker.exists()
