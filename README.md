# enterprise-ai-agent

企業 IT 維運助理，透過本機 Ollama 回答單次提問。網頁與 CLI 共用同一個 Ollama 用戶端。

## 啟動本機網頁

請先安裝 Python 3.11、uv 和 Ollama，啟動 Ollama 後在專案根目錄執行以下指令。已有模型時可略過下載。

```powershell
uv sync
ollama pull qwen2.5:3b
uv run uvicorn enterprise_ai_agent.web:app --host 127.0.0.1 --port 8000
```

開啟 [http://127.0.0.1:8000](http://127.0.0.1:8000)，輸入問題並按「送出問題」或 Ctrl + Enter。按 Ctrl + C 停止網頁服務。

執行紀錄顯示本頁最近 20 筆請求，重新整理後清除。請求結束後會顯示後端回傳的 `steps`，包含各次模型呼叫和工具請求的名稱、狀態及耗時。總耗時包含整個 Agent Loop，不含瀏覽器往返時間。

## Agent Loop

網頁使用 Ollama 原生 `/api/chat`，需選用支援工具呼叫的模型。試問「公司 VPN 連線 SOP 是什麼？」或「什麼是 DNS？」。模型自行決定直接回答或呼叫工具。每次提問有獨立的訊息歷程，CLI 維持原有單次問答。

唯一註冊的工具 `search_knowledge` 以 1 至 200 字的關鍵字查詢 VPN、印表機及密碼重設 SOP。這些都是課程示範用的模擬企業內部資料。工具結果會交回模型，由模型決定下一步。

每次請求最多呼叫模型 5 次、執行工具 5 次。未註冊工具及不合規的參數會被拒絕，紀錄標示為 `rejected`。若工具失敗、遭拒或達上限仍無法完成，API 回傳 502 並保留已發生的步驟。

## 設定與 CLI

預設使用 `http://localhost:11434` 與 `qwen2.5:3b`。如需變更，請在啟動服務或 CLI 前於同一個 PowerShell 視窗設定環境變數。

```powershell
$env:OLLAMA_URL = "http://localhost:11434"
$env:OLLAMA_MODEL = "qwen2.5:3b"
uv run enterprise-ai-agent "如何檢查磁碟空間？"
```

## API 與測試

`POST /api/chat` 接受 JSON，例如 `{"question":"如何檢查磁碟空間？"}`。去除前後空白後限 1 至 4,000 字。成功時回傳 `answer`、`model`、`status` 與 `elapsed_ms`。輸入不符回傳 422，模型回應異常為 502，無法連線為 503，逾時為 504。

執行 `uv run pytest` 可測試 CLI、用戶端與網頁 API，測試會模擬 Ollama 的 HTTP 回應。
