from pathlib import Path

import httpx
import pytest

from enterprise_ai_agent import rag, mcp_client


def test_rebuild_and_remove_stale(index: Path, tmp_path: Path) -> None:
    chunks = rag.read_chunks(Path("knowledge"))
    assert len({c.file for c in chunks}) >= 5
    assert rag.build_index() == len(chunks)
    with rag.database() as db:
        collection = db.get_collection(rag.COLLECTION, embedding_function=None)
        assert collection.count() == len(chunks)
        assert set(collection.get()["ids"]) == {c.id for c in chunks}
    (tmp_path / "new.md").write_text(
        "# VPN\n文件識別碼：NEW\n## 更新\n新版本", encoding="utf8"
    )
    assert rag.build_index(tmp_path) == 1
    hit, = rag.search("VPN").sources
    assert (hit.id, hit.file, hit.section, hit.text) == ("NEW:1", "new.md", "更新", "新版本")


def test_vector_top_k_and_empty(index: Path) -> None:
    hit, = rag.search("印表機", top_k=1).sources
    assert hit.file == "printer.md"
    assert len(rag.search("VPN").sources) == 2
    assert rag.search("旅遊補助").sources == []


def test_model_mismatch(index: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "another")
    with pytest.raises(rag.RagError, match="嵌入模型"):
        rag.search("VPN")


def test_missing_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "missing"))
    with pytest.raises(mcp_client.MCPFailure, match="找不到向量索引"):
        mcp_client.search_knowledge("VPN")


def test_invalid_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path))
    with pytest.raises(rag.RagError, match="ChromaDB"):
        rag.search("VPN")


@pytest.mark.parametrize("response", [
    httpx.Response(404, request=httpx.Request("POST", "http://test")),
    httpx.Response(200, json={"embeddings": [[0, 0]]}, request=httpx.Request("POST", "http://test")),
])
def test_embedding_failure(monkeypatch: pytest.MonkeyPatch, response: httpx.Response) -> None:
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: response)
    with pytest.raises(rag.RagError, match="Ollama"):
        rag.embed(["VPN"])
