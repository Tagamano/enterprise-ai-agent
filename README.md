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

唯讀工具 `search_knowledge` 以 1 至 200 字的關鍵字查詢 VPN、印表機及密碼重設 SOP。這些都是課程示範用的模擬企業內部資料。查詢結果會交回模型，由模型決定下一步。

## 本機模擬工單

試問「請建立工單：辦公室印表機卡紙，類別硬體，優先程度中。」當模型選擇 `create_ticket`，後端驗證標題、描述、類別與優先程度，儲存草稿並結束本輪。模型沒有批准工具，對話文字不會成為確認操作。

1. 核對「本機模擬工單」預覽。請勿輸入真實密碼或敏感資料。
2. 在 15 分鐘內按「確認建立」或「取消」。確認才會產生 IT 編號，狀態為「待處理」。取消或過期後需重新提出。
3. 同一瀏覽器工作階段可重新整理以查看待確認請求及最近 10 張工單。這是本機示範，沒有帳號登入，清除工作階段 Cookie 後將無法再透過網頁查閱舊資料。

`GET /api/tickets` 查閱目前工作階段的草稿與工單。`POST /api/tickets/{id}/decision` 僅接受 `{"action":"confirm"}` 或 `{"action":"cancel"}`，必須帶原工作階段 Cookie。找不到或不屬於此工作階段時回傳 404，已決定或已過期時回傳 409。確認會在同一 SQLite 交易內更新請求、建立工單並記錄事件。

草稿、工單及操作紀錄保存在啟動目錄下的 `data/tickets.sqlite3`，已由 Git 忽略。資料不會自動清除，也不會送往企業工單系統。

每次請求最多呼叫模型 5 次、執行工具 5 次。未註冊工具及不合規的參數會被拒絕，紀錄標示為 `rejected`。工具失敗、遭拒或達上限仍無法完成時，API 回傳 502，逾時則回傳 504，並保留已發生的步驟。

## MCP 工具通訊

執行 `uv sync` 安裝官方 Python SDK。啟動網頁後不需另開 MCP 服務或網路連接埠。

1. Agent 驗證工具名稱和參數後，`mcp_client.py` 使用目前的 Python 直譯器執行 `-m enterprise_ai_agent.mcp_server`。每次查詢啟動一個子程序。
2. Client 透過標準輸入與輸出（stdio）交換 MCP JSON-RPC 訊息，建立 `ClientSession`、完成初始化，再用 `tools/call` 呼叫 `search_knowledge`。
3. Server 使用既有的模擬 SOP 搜尋邏輯，將文字結果經 MCP 傳回 Agent。SDK 在離開工作階段時關閉管線並回收子程序。

每次查詢的逾時設定為 20 秒。若連線或工具失敗，Agent 立即停止，不使用本機備援。網頁顯示 `MCP 工具 (stdio)` 與包含程序啟停的耗時。驗證遭拒的請求不會啟動子程序。

執行 `uv run pytest tests/test_mcp.py -q` 可獨立驗證子程序通訊、工具錯誤與逾時關閉，不需啟動 Ollama。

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
