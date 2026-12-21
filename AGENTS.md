# enterprise-ai-agent

碩士班期末專案「可自我改進的企業 AI 智慧 IT 維運助理」。目標是協助使用者排查 IT 問題，並透過評估結果持續改善回答品質。

## 目前架構

- 使用 Python 3.11、uv、GitHub 與本機 Ollama，保留 src/enterprise_ai_agent/ 套件結構。
- __main__.py 處理命令列輸入、輸出與結束碼。ollama_client.py 使用 httpx 呼叫 POST /api/generate，一次取得完整回答。
- 網頁由 FastAPI web.py 提供。agent.py 使用 Ollama 原生 /api/chat 進行多輪工具呼叫。每次提問最多呼叫模型 5 次及執行工具 5 次。tools.py 註冊唯讀 search_knowledge，使用模擬企業 SOP。執行紀錄只呈現實際發生的步驟。
- OLLAMA_URL 預設為 http://localhost:11434，OLLAMA_MODEL 預設為 qwen2.5:3b。從程序環境讀取設定。
- search_knowledge 經 mcp_client.py 使用官方 SDK 的 stdio transport 與 mcp_server.py 子程序通訊。僅由 Server 執行搜尋，MCP 失敗時不可改用本機備援。標準輸出保留給 MCP 訊息。
- 用 `uv sync` 建立環境，以 `uv run enterprise-ai-agent "如何檢查磁碟空間？"` 提問。省略問題時會提示輸入。

## 後續規劃

後續建立固定的 10 題評估集，記錄失敗案例，並以相同題目比較自我改進前後的表現。後續整合 Docker Compose 與 GitHub Actions。以上功能尚未實作。

## 開發規範

- 更新 knowledge/ 文件或 OLLAMA_EMBED_MODEL 後以 `uv run build-index` 重建 ChromaDB。search_knowledge 只透過 MCP Server 執行 rag.py 的向量檢索。前端引用必須取自實際結果。測試使用暫存 CHROMA_PATH 與模擬嵌入端點，勿提交持久化索引。

- create_ticket 僅提出本機工單草稿，Agent 必須停下等待人工操作。確認與取消僅由獨立 API 接受，核對瀏覽器工作階段與期限。SQLite 檔案不得提交，測試使用暫存資料庫。

- 使用 uv add 管理執行依賴，開發依賴加上 --dev，同步維護 pyproject.toml 與 uv.lock。
- 函式加上型別註記，分開處理命令列與 HTTP 邏輯。外部呼叫需設定逾時、驗證回應並提供可理解的錯誤訊息。
- 修改後執行 `uv run pytest`。單元測試模擬 HTTP 回應，涵蓋成功與失敗情境，避免依賴本機模型。
- 不提交 .env、憑證、虛擬環境或快取。未經使用者指示，不執行 git commit 或 git push。
