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

執行紀錄顯示本頁最近 20 筆請求，重新整理後清除。模型名稱與耗時來自後端，耗時從呼叫 Ollama 用戶端開始計算，不含瀏覽器往返時間。若未取得後端結果，僅顯示請求狀態。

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
