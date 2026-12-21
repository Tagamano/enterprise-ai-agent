"""Build and query the local course SOP index."""

import math
import os
import re
import sys
from contextlib import contextmanager
from collections.abc import Iterator
from typing import TYPE_CHECKING
from pathlib import Path
from time import perf_counter

import httpx
from pydantic import BaseModel

if TYPE_CHECKING:
    from chromadb.api import ClientAPI

COLLECTION = "enterprise_sop_v1"
MIN_SCORE = 0.55


class RagError(Exception):
    """Safe diagnostic for CLI and MCP users."""


class Chunk(BaseModel):
    id: str
    file: str
    title: str
    section: str
    text: str


class SearchResult(BaseModel):
    sources: list[Chunk]
    elapsed_ms: float


def model() -> str:
    return os.getenv("OLLAMA_EMBED_MODEL", "qwen3-embedding:0.6b")


def db_path() -> Path:
    return Path(os.getenv("CHROMA_PATH", "data/chroma"))


def read_chunks(folder: Path) -> list[Chunk]:
    chunks = []
    seen = set()
    for path in sorted(folder.glob("*.md")):
        header, *sections = re.split(r"^## +", path.read_text("utf-8-sig"), flags=re.M)
        title = re.search(r"^# +(.+)", header)
        code = re.search(r"^文件識別碼：([\w-]+)\s*$", header, re.M)
        if not title or not code or not sections or code[1] in seen:
            raise RagError(f"{path.name} 標題、文件識別碼或段落缺漏或重複。")
        seen.add(code[1])
        for i, part in enumerate(sections, 1):
            section, _, body = part.partition("\n")
            if not section.strip() or not body.strip():
                raise RagError(f"{path.name} 有空白段落。")
            chunks.append(Chunk(id=f"{code[1]}:{i}", file=path.name, title=title[1].strip(),
                                section=section.strip(), text=body.strip()))
    if not chunks:
        raise RagError("找不到 Markdown 文件，請從專案根目錄建立索引。")
    return chunks


def embed(texts: list[str]) -> list[list[float]]:
    url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    try:
        response = httpx.post(f"{url}/api/embed", timeout=httpx.Timeout(180, connect=5),
                              json={"model": model(), "input": texts, "truncate": False})
        response.raise_for_status()
        vectors = response.json()["embeddings"]
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise ValueError
        for v in vectors:
            if (not isinstance(v, list) or not any(v) or len(v) != len(vectors[0])
                    or not all(type(x) in (int, float) and math.isfinite(x) for x in v)):
                raise ValueError
        return vectors
    except httpx.TimeoutException as exc:
        raise RagError("Ollama 向量化逾時。") from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise RagError(f"Ollama 向量化失敗，請檢查 OLLAMA_URL 與模型 {model()}。") from exc
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        raise RagError("Ollama 回傳無效的嵌入向量。") from exc


@contextmanager
def database() -> Iterator["ClientAPI"]:
    try:
        import chromadb
        from chromadb.config import Settings

        settings = Settings(anonymized_telemetry=False)
        with chromadb.PersistentClient(path=str(db_path()), settings=settings) as client:
            yield client
    except RagError:
        raise
    except Exception as exc:
        raise RagError("ChromaDB 索引讀寫失敗，請檢查 CHROMA_PATH、權限並重建索引。") from exc


def build_index(folder: Path = Path("knowledge")) -> int:
    chunks = read_chunks(folder)
    vectors = embed([f"{c.title}\n{c.section}\n\n{c.text}" for c in chunks])
    with database() as client:
        # Prepare a complete replacement before retiring the previous index.
        staging = COLLECTION + "_building"
        names = {c.name for c in client.list_collections()}
        if staging in names:
            client.delete_collection(staging)
        index = client.create_collection(
            staging, embedding_function=None, configuration={"hnsw": {"space": "cosine"}},
            metadata={"model": model(), "size": len(chunks)},
        )
        index.add(ids=[c.id for c in chunks], documents=[c.text for c in chunks],
                  metadatas=[c.model_dump(exclude={"text"}) for c in chunks], embeddings=vectors)
        if index.count() != len(chunks):
            raise RagError("ChromaDB 寫入筆數不符。")
        if COLLECTION in names:
            client.delete_collection(COLLECTION)
        index.modify(name=COLLECTION)
    return len(chunks)


def search(query: str, top_k: int = 3) -> SearchResult:
    start = perf_counter()
    if not db_path().is_dir():
        raise RagError("找不到向量索引，請先執行 uv run build-index。")
    with database() as client:
        index = client.get_collection(COLLECTION, embedding_function=None)
        meta = index.metadata or {}
        size = index.count()
        if meta.get("model") != model() or not size or size != meta.get("size"):
            raise RagError("索引不完整或嵌入模型已變更，請重新執行 uv run build-index。")
        hits = index.query(query_embeddings=embed([query]), n_results=min(top_k, size))
        threshold = 0.50 if len(query) <= 5 else MIN_SCORE
        sources = []
        for info, text, distance in zip(hits["metadatas"][0], hits["documents"][0],
                                        hits["distances"][0], strict=True):
            if 1 - distance >= threshold:
                sources.append(Chunk(**info, text=text))
        return SearchResult(sources=sources, elapsed_ms=round((perf_counter() - start) * 1000, 2))


def main() -> None:
    try:
        count = build_index()
    except (RagError, OSError, UnicodeError) as exc:
        sys.exit(f"索引建立失敗：{exc}")
    print(f"已索引 {count} 個段落，模型 {model()}，資料庫 {db_path()}")


if __name__ == "__main__":
    main()
