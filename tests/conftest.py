"""The real MCP subprocess uses this loopback embedding double, never Ollama."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from enterprise_ai_agent import rag


def vector(text: str) -> list[float]:
    topics = ("VPN", "印表機", "密碼", "辦公室網路", "系統權限")
    title = text.splitlines()[0]
    values = [float(topic in title) for topic in topics]
    return values + [float(not any(values))]


class EmbedHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/api/embed" or payload["model"] != "test-embed":
            self.send_error(404)
            return
        vectors = [vector(text) for text in payload["input"]]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"embeddings": vectors}).encode())


@pytest.fixture
def index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    path = tmp_path / "vectors"
    with ThreadingHTTPServer(("127.0.0.1", 0), EmbedHandler) as server:
        monkeypatch.setenv("CHROMA_PATH", str(path))
        monkeypatch.setenv("OLLAMA_EMBED_MODEL", "test-embed")
        monkeypatch.setenv("OLLAMA_URL", f"http://127.0.0.1:{server.server_port}")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            rag.build_index()
            yield path
        finally:
            server.shutdown()
            thread.join()
